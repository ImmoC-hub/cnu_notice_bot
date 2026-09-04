import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update, delete, text, func
from sqlalchemy.dialects.postgresql import insert

from pathlib import Path

from models import Base, Notice, Team, Site, Subscription

from config import settings


def _migrate_discord_tables(conn):
    """디스코드 시절의 테이블을 슬랙 스키마와 충돌하지 않게 치워둔다.

    옛 guilds/subscriptions/scraps는 ID가 BigInteger라 슬랙의 'T01ABC' 같은
    문자열을 담을 수 없고, 디스코드 서버 ID는 슬랙에서 아무 의미가 없어 옮길
    수도 없다. 지우지 않고 이름만 바꿔두므로 필요하면 백업 테이블에서 꺼내볼
    수 있다.
    """
    old = conn.execute(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'subscriptions' AND column_name = 'guild_id'"
        )
    ).first()
    if not old:
        return

    for stmt in (
        "ALTER TABLE IF EXISTS scraps RENAME TO scraps_discord_backup",
        "ALTER TABLE IF EXISTS subscriptions RENAME TO subscriptions_discord_backup",
        "ALTER TABLE IF EXISTS guilds RENAME TO guilds_discord_backup",
    ):
        conn.execute(text(stmt))

    print("디스코드 시절 테이블을 *_discord_backup 으로 옮겼습니다.")


def init_db():

    global session

    #PostgreSQL 사용.
    engine = create_engine(settings.db_path, echo=False)
    print("세션만드는 중...")
    session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )
    print("세션생성완료!")

    # 테이블을 만들기 전에 옛 스키마부터 치운다.
    with engine.begin() as conn:
        _migrate_discord_tables(conn)

    Base.metadata.create_all(bind=engine)
    print("모델 생성 완료!")

    # create_all은 이미 존재하는 테이블을 바꿔주지 않으므로 여기서 직접 보충한다.
    with engine.begin() as conn:
        conn.execute(
            text("ALTER TABLE sites ADD COLUMN IF NOT EXISTS detail_url_template VARCHAR")
        )
        # 클로드 알림 경로를 걷어내면서 쓸모없어진 컬럼.
        conn.execute(
            text("ALTER TABLE notices DROP COLUMN IF EXISTS notified_claude")
        )
        # 스크랩 기능을 걷어내면서 쓸모없어진 테이블. (디스코드 백업 테이블은 그대로 둔다)
        conn.execute(
            text("DROP TABLE IF EXISTS scraps")
        )
    print("스키마 마이그레이션 확인 완료!")

# ==========Notice DB===================

def reset_db_notice():
    with session() as db:
        try:
            db.execute(delete(Notice))
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"DB 리셋 중 오류발생 : {exc}")


def count_notices(list_url:str)->int:
    """해당 목록으로 저장된 공지 수. (첫 실행인지 판별할 때 쓴다)"""
    with session() as db:
        return db.scalar(
            select(func.count())
            .select_from(Notice)
            .where(Notice.site_url==list_url)
        ) or 0


def get_new(list_url:str, current:list[Notice])->list[Notice]:

    if current == None:
        print("1페이지를 불러오지 못했습니다.")
    current_by_title = {n.title:n for n in current}
    current_titles = set(current_by_title.keys())

    with session() as db:

        existing_titles = set(db.scalars(select(Notice.title)
                            .where(Notice.site_url==list_url)).all())

        to_add_titles = current_titles - existing_titles
        to_remove_titles = existing_titles - current_titles

        if to_remove_titles:
            db.execute(
                delete(Notice)
                .where(Notice.site_url==list_url)
                .where(Notice.title.in_(to_remove_titles))
            )

        for new in to_add_titles:
            notice = current_by_title[new]
            db.add(
                Notice(
                    site_url=list_url,
                    url=notice.url,
                    title=notice.title,
                    date=notice.date
                )
            )

        db.commit()

    new_notices = [current_by_title[t] for t in to_add_titles]

    return new_notices


def get_new_feed(feed_key:str, items:list[Notice])->list[Notice]:
    """피드 항목 중 아직 안 보낸 것만 돌려주고, 보낸 것으로 기록한다.

    크롤러용 get_new과 달리 목록에서 빠진 항목을 지우지 않는다. 피드는 매번
    내용이 통째로 바뀌기 때문에, 지웠다가는 예전 항목이 다시 올라왔을 때
    또 발송된다.
    """
    with session() as db:

        existing = set(db.scalars(select(Notice.url)
                        .where(Notice.site_url==feed_key)).all())

        new_items = []
        for item in items:
            if item.url in existing:
                continue
            existing.add(item.url)  # 같은 피드 안의 중복 id도 한 번만 보낸다
            new_items.append(item)
            db.add(
                Notice(
                    site_url=feed_key,
                    url=item.url,
                    title=item.title,
                    date=item.date,
                )
            )

        db.commit()

    return new_items


def forget_feed(feed_key:str, items:list[Notice])->None:
    """보내지 못한 항목을 '보냄' 기록에서 지운다.

    get_new_feed는 발송 전에 미리 기록해둔다. 그래야 같은 메세지를 두 번
    읽어도(이벤트 + 따라잡기) 두 번 나가지 않는다. 그런데 그 뒤 발송이
    실패하면 보내지도 않은 항목이 보낸 것으로 남아 영영 다시 시도하지
    않게 된다. 그래서 발송에 실패한 항목은 여기서 도로 지운다.
    """
    urls = [item.url for item in items if item.url]
    if not urls:
        return

    with session() as db:
        db.execute(
            delete(Notice)
            .where(Notice.site_url==feed_key)
            .where(Notice.url.in_(urls))
        )
        db.commit()

#======================Subscription DB==========================

def subscribe(team_id:str, site_name:str, enabled:bool)->str:
    with session() as db:
        try:
            db.execute(
                update(Subscription)
                .where(Subscription.team_id==team_id)
                .where(Subscription.site_name==site_name)
                .values(enabled=enabled)
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"subscribe() 중 오류 발생: {exc}")
            return f"*{site_name}* 의 구독 설정 중 오류가 발생했습니다."
        if enabled:
            return f"*{site_name}*의 공지를 구독했습니다."
        else:
            return f"*{site_name}*의 공지를 구독 해제했습니다."


def read_subscription(team_id:str, site_name:str):
    stmt = (select(Subscription)
            .where(Subscription.team_id==team_id)
            .where(Subscription.site_name==site_name))
    with session() as db:
        return db.scalars(stmt).one_or_none()


def set_channel(team_id:str, site_name:str, channel_id:str):
    with session() as db:
        try:
            db.execute(
                update(Subscription)
                .where(Subscription.team_id==team_id)
                .where(Subscription.site_name==site_name)
                .values(channel_id=channel_id)
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"set_channel() 중 오류 발생: {exc}")
            return f"*{site_name}*의 공지 수신 채널 변경 중 오류가 발생했습니다."
        return f"*{site_name}*의 공지 수신 채널을 <#{channel_id}> 로 변경했습니다."


def get_subscribers_by_site(site_name:str)->list[Subscription]:
    with session() as db:
        stmt = (select(Subscription)
                .join(Team, Team.team_id == Subscription.team_id)
                .where(Subscription.site_name==site_name)
                .where(Subscription.enabled.is_(True))
                .where(Team.agreement.is_(True)))
        return list(db.scalars(stmt).all())


def get_sites_by_subscriber(team_id:str)->list[Subscription]:
    with session() as db:
        stmt = select(Subscription).where(Subscription.team_id==team_id)
        return list(db.scalars(stmt).all())


# ==========Team DB===================

def read_team(team_id:str)->Team|None:
    with session() as db:
        stmt = select(Team).where(Team.team_id==team_id)
        return db.scalars(stmt).one_or_none()


def create_team(team_id:str, channel_id:str)->str:
    stmt_team = insert(Team).values(
        team_id=team_id,
        channel_id=channel_id,
        agreement=True
    ).on_conflict_do_nothing()

    with session() as db:
        try:
            db.execute(stmt_team)
            site_list = list(db.scalars(select(Site.site_name)).all())
            for site_name in site_list:
                stmt_sub = insert(Subscription).values(
                    team_id=team_id,
                    site_name=site_name,
                    channel_id=channel_id,
                    enabled=site_name in settings.base_site,
                ).on_conflict_do_nothing()
                db.execute(stmt_sub)
            db.commit()
            return "등록이 정상완료되었습니다."
        except Exception as exc:
            db.rollback()
            print(f"워크스페이스 추가 중 오류 발생! : {exc}")
            return "등록에 실패했습니다."


def delete_team(team_id:str):
    with session() as db:
        try:
            db.execute(delete(Team).where(Team.team_id==team_id))
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"워크스페이스 삭제 중 오류 발생! : {exc}")


def read_receive(team_id:str)->bool|None:
    with session() as db:
        return db.scalar(select(Team.agreement).where(Team.team_id==team_id))


def update_receive(team_id:str, agreement:bool):
    with session() as db:
        try:
            db.execute(update(Team)
                    .where(Team.team_id==team_id)
                    .values(agreement=agreement)
                    )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"전체 수신 여부 수정 중 오류 발생!\n{exc}")


def read_base_channel(team_id:str)->str|None:
    with session() as db:
        return db.scalar(select(Team.channel_id).where(Team.team_id==team_id))


def change_base_channel(team_id:str, channel_id:str)->str:
    with session() as db:
        try:
            current = db.scalar(
                select(Team.channel_id)
                .where(Team.team_id==team_id)
                )
            db.execute(
                update(Team)
                .where(Team.team_id==team_id)
                .values(channel_id=channel_id)
                )
            db.execute(
                update(Subscription)
                .where(Subscription.team_id==team_id)
                .where(Subscription.channel_id==current)
                .values(channel_id=channel_id)
                )
            db.commit()
            return f"기본 채널을 <#{channel_id}> 로 변경했습니다."

        except Exception as exc:
            db.rollback()
            print(f"수신 채널 수정 중 오류 발생!\n{exc}")
            return "기본 채널 변경에 실패했습니다."


#=================================Site DB================================

def reset_db_site():
    try:
        raw = Path(settings.json_path).read_text(encoding="utf-8")
    except Exception as exc:
        print(f"json 불러오는 도중 문제 발생! 에러 메세지 : {exc}")
        return
    data = json.loads(raw)
    items = [Site(**item) for item in data["sites"]]
    if not items: print("JSON 파일이 비었습니다.")
    with session() as db:
        try:
            db.execute(delete(Site))
            db.add_all(items)
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"Site 리셋 중 오류: {exc}")


def update_db_site_all():
    raw = Path(settings.json_path).read_text(encoding="utf-8")
    data = json.loads(raw)
    items = [Site(**item) for item in data["sites"]]
    if not items: print("JSON 파일이 비었습니다.")
    with session() as db:
        try:
            for item in items:
                exists = db.scalar(select(Site.site_name).where(Site.site_name == item.site_name))
                if exists:
                    db.execute(
                        update(Site)
                        .where(Site.site_name == item.site_name)
                        .values(
                            url=item.url,
                            list_date_key=item.list_date_key,
                            content_body_key=item.content_body_key,
                            content_file_key=item.content_file_key,
                            content_image_key=item.content_image_key,
                            detail_url_template=item.detail_url_template,
                        )
                    )
                else:
                    db.add(item)
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"Site 갱신 중 오류: {exc}")


def add_site(site: Site) -> None:
    """새 사이트를 upsert하고, 기존 모든 워크스페이스에 대해 구독 row를 만들어준다.

    사이트 하나 추가하겠다고 sites 테이블 전체를 지웠다 다시 채우면(reset_db_site)
    FK cascade 때문에 모든 워크스페이스의 구독 설정까지 같이 날아가므로, 그 대신
    이 함수로 site 하나만 upsert하고 부족한 Subscription row만 채워 넣는다.
    """
    with session() as db:
        try:
            stmt_site = insert(Site).values(
                site_name=site.site_name,
                url=site.url,
                list_date_key=site.list_date_key,
                content_body_key=site.content_body_key,
                content_file_key=site.content_file_key,
                content_image_key=site.content_image_key,
                detail_url_template=site.detail_url_template,
            ).on_conflict_do_update(
                index_elements=[Site.site_name],
                set_=dict(
                    url=site.url,
                    list_date_key=site.list_date_key,
                    content_body_key=site.content_body_key,
                    content_file_key=site.content_file_key,
                    content_image_key=site.content_image_key,
                    detail_url_template=site.detail_url_template,
                ),
            )
            db.execute(stmt_site)

            teams = list(db.scalars(select(Team)).all())
            enabled = site.site_name in settings.base_site
            for team in teams:
                stmt_sub = insert(Subscription).values(
                    team_id=team.team_id,
                    site_name=site.site_name,
                    channel_id=team.channel_id,
                    enabled=enabled,
                ).on_conflict_do_nothing()
                db.execute(stmt_sub)

            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"사이트 추가 중 오류 발생: {exc}")
            raise


def upsert_site_json(site: Site) -> None:
    """sites_info.json에 site 하나를 upsert(있으면 갱신, 없으면 추가)한다."""
    path = Path(settings.json_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"json 불러오는 도중 문제 발생! 에러 메세지 : {exc}")
        data = {"version": 1, "sites": []}

    entry = {
        "site_name": site.site_name,
        "url": site.url,
        "list_date_key": site.list_date_key,
        "content_body_key": site.content_body_key,
    }
    if site.content_file_key:
        entry["content_file_key"] = site.content_file_key
    if site.content_image_key:
        entry["content_image_key"] = site.content_image_key
    if site.detail_url_template:
        entry["detail_url_template"] = site.detail_url_template

    sites = [s for s in data.get("sites", []) if s.get("site_name") != site.site_name]
    sites.append(entry)
    sites.sort(key=lambda s: s.get("site_name", ""))

    data["sites"] = sites
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8"
    )


def read_all_site_name()->list[str]:
    with session() as db:
        return sorted(db.scalars(select(Site.site_name)).all())


def read_site(site_name:str)->Site|None:
    with session() as db:
        stmt = select(Site).where(Site.site_name == site_name)
        return db.scalars(stmt).one_or_none()


def read_site_by_url(url: str) -> Site | None:
    with session() as db:
        stmt = select(Site).where(Site.url == url)
        return db.scalars(stmt).one_or_none()
