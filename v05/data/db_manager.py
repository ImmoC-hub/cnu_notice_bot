from v05.models import Base, Notice, ImportantNotice

from v05.config import Settings

from sqlalchemy import create_engine  # DB 엔진(연결/실행의 핵심 객체) 생성 함수
from sqlalchemy.orm import sessionmaker  # DB 세션(Session) 생성기(factory) 만들기
from sqlalchemy import select, delete

# 테이블 없을 시 생성
def init_db(settings: Settings):  # 정의된 ORM 모델들을 실제 DB에 테이블로 생성(없으면 생성)

    global SessionLocal

    engine = create_engine(f"sqlite:///{settings.db_path}", echo=False)  # sqlite 파일 DB로 연결하는 엔진 생성(로그 출력 끔.)

    SessionLocal = sessionmaker(  # 세션 생성기(=SessionLocal() 호출 시 세션 인스턴스 생성)
        bind=engine,  # 이 세션이 사용할 엔진 지정
        autoflush=False,  # 쿼리 전에 자동 flush(미커밋 변경사항 반영) 비활성화
        expire_on_commit=False,  # commit 후 객체 속성 만료(expire) 비활성화(commit 후에도 값 유지)
    )

    Base.metadata.create_all(bind=engine)  # Base에 등록된 모든 테이블을 엔진에 바인딩해서 생성


# 테이블 새로 고침
def renew_table(current : list[Notice]) -> list[Notice]:

    current_by_url = {n.url:n for n in current}     # (딕셔너리 컴프리헨션) URL을 키로 삼아 NoticeItem을 빠르게 찾기 위한 인덱스 생성
    current_urls = set(current_by_url.keys())        # 현재 크롤링된 공지들의 URL만 "집합(set)"으로 뽑음(차집합 계산용)
    
    print("current len:", len(current))
    print("current_urls len:", len(current_urls))

    with SessionLocal() as db:

        print("DB file:", db.get_bind().url)
        existing_urls = set(db.scalars(select(Notice.url)).all())
        print("existing_urls len:", len(existing_urls))

        to_add_urls = current_urls - existing_urls   # "크롤링에는 있는데 DB에는 없는" URL => DB에 새로 추가할 대상
        to_remove_urls = existing_urls - current_urls# "DB에는 있는데 크롤링에는 없는" URL => DB에서 삭제할 대상(페이지에서 내려간 공지)

        if to_add_urls:
            print("새로운 공지 있음!")
        else:
            print("새로운 공지 없음!")

                # 삭제
        if to_remove_urls:                           # 삭제할 게 있을 때만 DELETE 실행(빈 set이면 쿼리 날릴 필요 없음)
            db.execute(                              # SQLAlchemy Core/ORM 혼합 스타일: DELETE 문을 실행
                delete(Notice).where(                # Notice 테이블에서 조건에 맞는 행 삭제
                    Notice.url.in_(to_remove_urls)   # url이 삭제 대상 URL 집합에 포함되는 행만 삭제 (SQL의 IN (...) )
                )
            )

        # 추가
        for u in to_add_urls:                        # 추가해야 할 URL들을 하나씩 처리
            item = current_by_url[u]                 # 위에서 만든 딕셔너리 인덱스로, URL에 해당하는 NoticeItem을 O(1)에 꺼냄
            db.add(                                  # DB 세션에 INSERT할 ORM 객체를 추가(아직 commit 전이라 실제 반영은 아님)
                Notice(                              # Notice ORM 객체 생성(= DB에 들어갈 한 행)
                    url=item.url,                    # PK(또는 유니크 키)로 쓰는 URL 저장
                    title=item.title,                # 공지 제목 저장
                    date=item.date,              # 공지 날짜 저장(YYYY-MM-DD 같은 ISO 문자열을 기대)
                )
            )

        db.commit()                                  # 지금까지의 DELETE/INSERT 변경사항을 DB에 확정 반영(트랜잭션 커밋)

    new_notices = [current_by_url[u] for u in to_add_urls]

    return new_notices


# 공지 목록 확인
def get_list() -> list[Notice]:
    with SessionLocal() as db:
        return db.scalars(select(Notice)).all()


# 스크랩 여부 확인
def is_scrapped(notice:Notice|ImportantNotice)->bool:
    with SessionLocal() as db:
        return db.get(ImportantNotice, notice.url)


# 스크랩하기
def make_scrapped(notice:Notice, content:str):
    with SessionLocal() as db:
        db.add(
            ImportantNotice(
                url=notice.url,
                title=notice.title,
                date=notice.date,
                content=content
            )
        )
        db.commit()


# 스크랩 풀기
def dismiss_scrapped(url:str):
    with SessionLocal() as db:
        db.execute(                              # SQLAlchemy Core/ORM 혼합 스타일: DELETE 문을 실행
                delete(ImportantNotice).where(ImportantNotice.url==url)
            )
        db.commit()

# 스크랩 전체 조회
def get_allscrap()->list[ImportantNotice]:
    with SessionLocal() as db:
        return db.scalars(select(ImportantNotice)).all()


# DB 초기화
def reset_db():

    with SessionLocal() as db:
        db.execute(delete(Notice))
        db.execute(delete(ImportantNotice))
        db.commit()    

