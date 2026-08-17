import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update, delete, text
from sqlalchemy.dialects.postgresql import insert

from pathlib import Path

from models import Base,Notice,Guild,Site,Subscription,User

from config import settings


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
    Base.metadata.create_all(bind=engine)
    print("모델 생성 완료!")

    # create_all은 이미 존재하는 테이블에 새 컬럼을 추가해주지 않으므로,
    # 나중에 추가된 컬럼은 여기서 직접 보충한다. (기존 데이터는 그대로 유지)
    with engine.begin() as conn:
        conn.execute(
            text("ALTER TABLE sites ADD COLUMN IF NOT EXISTS detail_url_template VARCHAR")
        )
        conn.execute(
            text(
                "ALTER TABLE notices ADD COLUMN IF NOT EXISTS "
                "notified_claude BOOLEAN NOT NULL DEFAULT FALSE"
            )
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


# 디스코드 봇이 크롤링해서 DB에 넣어둔 공지들 중, 클로드 알림으로는 아직 안 보낸 것만 조회.
# (크롤링/신규판별은 get_new가 이미 처리했으므로 여기선 DB만 읽는다 — 중복 크롤링 방지)
def get_unnotified_claude() -> list[Notice]:
    with session() as db:
        notices = db.scalars(
            select(Notice)
            .where(Notice.notified_claude == False)
            .order_by(Notice.date)
        ).all()
        return list(notices)


def mark_notified_claude(urls: list[str]) -> None:
    if not urls:
        return
    with session() as db:
        db.execute(
            update(Notice)
            .where(Notice.url.in_(urls))
            .values(notified_claude=True)
        )
        db.commit()


#======================Subscription DB==========================

def subscribe(guild_id:int, site_name:str, enabled:bool)->str:
    with session() as db:
        try:
            db.execute(
                update(Subscription)
                .where(Subscription.guild_id==guild_id)
                .where(Subscription.site_name==site_name)
                .values(enabled=enabled)
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"subscribe() 중 오류 발생: {exc}")
            return f"**{site_name}** 의 구독 중 오류가 발생했습니다."
        if enabled:
            return f"**{site_name}**의 공지를 구독했습니다.\n이제부터 해당 사이트의 공지를 수신합니다."
        else:
            return f"**{site_name}**의 공지를 구독 해제했습니다.\n이제부터 해당 사이트의 공지를 수신하지 않습니다."


def read_subscription(guild_id:int, site_name:str):
    stmt = select(Subscription).where(Subscription.guild_id==guild_id).where(Subscription.site_name==site_name)
    with session() as db:
        sub = db.scalars(stmt).one_or_none()
        return sub

def set_channel(guild_id:int, site_name:str, channel_id:int):
    with session() as db:
        try:
            db.execute(
                update(Subscription)
                .where(Subscription.guild_id==guild_id)
                .where(Subscription.site_name==site_name)
                .values(channel_id=channel_id)
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"change_channel() 중 오류 발생: {exc}")
            return f"**{site_name}**의 공지 수신 채널 변경 중 오류가 발생했습니다."
        return f"**{site_name}**의 공지 수신 채널을 변경했습니다.\n현재 채널 : "

def get_subscribers_by_site(site_name:str)->list[Subscription]:
    with session() as db:
        stmt = (select(Subscription)
                .join(Guild, Guild.guild_id == Subscription.guild_id)
                .where(Subscription.site_name==site_name)
                .where(Subscription.enabled.is_(True))
                .where(Guild.agreement.is_(True)))
        subscribers=list(db.scalars(stmt).all())
        return subscribers
    
def get_sites_by_subscriber(guild_id:int)->list[Subscription]:
    with session() as db:
        stmt = (
            select(Subscription)
            .where(Subscription.guild_id==guild_id))
        enabled = list(db.scalars(stmt).all())
        return enabled
    

# ==========Guild DB=================== 

def read_guilds_list()->set[int]:
    with session() as db:
        existing_guilds=set(db.scalars(select(Guild.guild_id)).all())
        return existing_guilds

def read_guild(guild_id:int)->Guild|None:
    with session() as db:
        stmt = select(Guild).where(Guild.guild_id==guild_id)
        guild = db.scalars(stmt).one_or_none()
        if guild: return guild
        else : return None

def create_guild(guild_id:int,channel_id:int)->str:
    stmt_guild = insert(Guild).values(
        guild_id=guild_id,
        channel_id=channel_id,
        agreement=True
    ).on_conflict_do_nothing()

    with session() as db:
        try:
            db.execute(stmt_guild)
            site_list = list(db.scalars(select(Site.site_name)).all())
            for site_name in site_list:
                if site_name in settings.base_site:
                    stmt_sub_t = insert(Subscription).values(
                        guild_id=guild_id,
                        site_name=site_name,
                        channel_id=channel_id,
                        enabled=True
                    ).on_conflict_do_nothing()
                    db.execute(stmt_sub_t)
                else:
                    stmt_sub_f = insert(Subscription).values(
                        guild_id=guild_id,
                        site_name=site_name,
                        channel_id=channel_id,
                        enabled=False
                    ).on_conflict_do_nothing()

                    db.execute(stmt_sub_f)
            db.commit()
            return "등록이 정상완료되었습니다."
        except Exception as exc:
            db.rollback()
            print(f"유저 추가 중 오류 발생! : {exc}")
            return "등록에 실패했습니다."

def delete_guild(guild_id:int):
    with session() as db:
        try:    
            db.execute(delete(Guild).where(Guild.guild_id==guild_id))
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"유저 삭제 중 오류 발생! : {exc}")

def read_receive(guild_id:int)->bool|None:
    with session() as db:
        return db.scalar(select(Guild.agreement).where(Guild.guild_id==guild_id))
    
def read_all_receiver()->list[Guild]:
    with session() as db:
        stmt = select(Guild).where(Guild.agreement.is_(True))
        return list(db.scalars(stmt).all())

def update_receive(guild_id:int, agreement:bool):
    with session() as db:
        try:
            db.execute(update(Guild)
                    .where(Guild.guild_id==guild_id)
                    .values(agreement=agreement)
                    )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"전체 수신 여부 수정 중 오류 발생!\n{exc}")

def read_base_channel(guild_id:int)->int|None:
    with session() as db:
        return db.scalar(select(Guild.channel_id).where(Guild.guild_id==guild_id))

def change_base_channel(guild_id:int,channel_id:int)->str:
    with session() as db:
        try:
            current = db.scalar(
                select(Guild.channel_id)
                .where(Guild.guild_id==guild_id)
                )
            db.execute(
                update(Guild)
                .where(Guild.guild_id==guild_id)
                .values(channel_id=channel_id)
                )
            db.execute(
                update(Subscription)
                .where(Subscription.guild_id==guild_id)
                .where(Subscription.channel_id==current)
                .values(channel_id=channel_id)    
                )
            db.commit()
            return "기본 채널을 변경했습니다."
        
        except Exception as exc:
            db.rollback()
            print(f"수신 채널 수정 중 오류 발생!\n{exc}")
            return "기본 채널 변경에 실패했습니다."
        
    
#=================================Site DB================================

def reset_db_site():
    try:
        text = Path(settings.json_path).read_text(encoding="utf-8")
    except Exception as exc:
        print(f"json 불러오는 도중 문제 발생! 에러 메세지 : {exc}")
        return
    data = json.loads(text)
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
    text = Path(settings.json_path).read_text(encoding="utf-8")
    data = json.loads(text)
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
            print(f"Site 리셋 중 오류: {exc}")

def add_site(site: Site) -> None:
    """새 사이트를 upsert하고, 기존 모든 길드에 대해 구독 row를 만들어준다.

    사이트 하나 추가하겠다고 sites 테이블 전체를 지웠다 다시 채우면(reset_db_site)
    FK cascade 때문에 모든 길드의 구독 설정까지 같이 날아가므로, 그 대신 이 함수로
    site 하나만 upsert하고 부족한 Subscription row만 채워 넣는다.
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

            guilds = list(db.scalars(select(Guild)).all())
            enabled = site.site_name in settings.base_site
            for guild in guilds:
                stmt_sub = insert(Subscription).values(
                    guild_id=guild.guild_id,
                    site_name=site.site_name,
                    channel_id=guild.channel_id,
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

    sites = data.get("sites", [])
    for i, existing in enumerate(sites):
        if existing.get("site_name") == site.site_name:
            sites[i] = entry
            break
    else:
        sites.append(entry)

    data["sites"] = sites
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8"
    )


def read_all_site_name()->list[str]:
    with session() as db:
        sites = list(db.scalars(select(Site.site_name)).all())
        return sites

def read_site(site_name:str)->Site|None:
    with session() as db:
        stmt = select(Site).where(Site.site_name == site_name)
        return db.scalars(stmt).one_or_none()


def read_site_by_url(url: str) -> Site | None:
    with session() as db:
        stmt = select(Site).where(Site.url == url)
        return db.scalars(stmt).one_or_none()


# ============= USER DB ==========================

def create_user(user:User):
    stmt_insert=insert(User).values(
        user_id=user.user_id,
        google_refresh_token=user.google_refresh_token,
        google_access_token=user.google_access_token,
        google_token_expiry=user.google_token_expiry,
        linked_at=user.linked_at
    ).on_conflict_do_nothing()

    with session() as db:
        db.execute(stmt_insert)
        db.commit()
    

def read_one_user(user_id:int)->User:
    stmt_select=select(User).where(User.user_id == user_id)
    
    with session() as db:
        return db.scalars(stmt_select).one_or_none()