from dataclasses import dataclass                    # 간단한 데이터 컨테이너 클래스를 쉽게 만들기 위한 표준 라이브러리
from sqlalchemy import select, delete                # SQLAlchemy에서 SELECT/DELETE 쿼리를 만들 때 쓰는 함수

from cnu_bot.crawler.cnu_notice import fetch_page1_list, NoticeItem  # 공지 목록(1페이지) 크롤링 함수, 공지 아이템 타입(데이터 구조)
from cnu_bot.infra.models import Notice              # DB에 저장되는 Notice ORM 모델(테이블과 매핑된 클래스)


@dataclass(frozen=True)                             # dataclass로 자동 생성 + frozen=True로 "불변 객체"(필드 수정 불가)로 만듦
class SyncResult:                                    # sync 결과를 한 덩어리로 반환하기 위한 결과 타입
    added: list[NoticeItem]                          # 이번 동기화에서 "새로 추가된 공지" 목록(크롤링에서 가져온 형태)
    removed_count: int                               # 이번 동기화에서 "삭제된 공지" 개수(DB에서 제거된 URL 수)
    total_now: int                                   # 현재(크롤링 기준) 1페이지에 존재하는 총 공지 개수


def sync_page1_notices(list_url: str, SessionLocal) -> SyncResult:  # list_url로 크롤링 + DB와 비교해 추가/삭제 후 결과 반환
    current = fetch_page1_list(list_url)             # 공지 목록 페이지(1페이지)를 크롤링해서 NoticeItem 리스트로 가져옴
    current_by_url = {n.url: n for n in current}     # (딕셔너리 컴프리헨션) URL을 키로 삼아 NoticeItem을 빠르게 찾기 위한 인덱스 생성
    current_urls = set(current_by_url.keys())        # 현재 크롤링된 공지들의 URL만 "집합(set)"으로 뽑음(차집합 계산용)

    with SessionLocal() as db:                       # DB 세션 생성 + 블록 종료 시 자동 close (SessionLocal은 보통 sessionmaker)
        existing_urls = set(db.scalars(select(Notice.url)).all())  # DB에 저장된 Notice.url 전체를 SELECT해서 리스트로 받고, set으로 변환

        to_add_urls = current_urls - existing_urls   # "크롤링에는 있는데 DB에는 없는" URL => DB에 새로 추가할 대상
        to_remove_urls = existing_urls - current_urls# "DB에는 있는데 크롤링에는 없는" URL => DB에서 삭제할 대상(페이지에서 내려간 공지)

        # 삭제
        if to_remove_urls:                           # 삭제할 게 있을 때만 DELETE 실행(빈 set이면 쿼리 날릴 필요 없음)
            db.execute(                              # SQLAlchemy Core/ORM 혼합 스타일: DELETE 문을 실행
                delete(Notice).where(                # Notice 테이블에서 조건에 맞는 행 삭제
                    Notice.url.in_(to_remove_urls)   # url이 삭제 대상 URL 집합에 포함되는 행만 삭제 (SQL의 IN (...) )
                )
            )

        # 추가
        added_items: list[NoticeItem] = []           # 새로 추가된 공지들을 반환용으로 모아둘 리스트(크롤링 아이템 그대로 저장)
        for u in to_add_urls:                        # 추가해야 할 URL들을 하나씩 처리
            item = current_by_url[u]                 # 위에서 만든 딕셔너리 인덱스로, URL에 해당하는 NoticeItem을 O(1)에 꺼냄
            db.add(                                  # DB 세션에 INSERT할 ORM 객체를 추가(아직 commit 전이라 실제 반영은 아님)
                Notice(                              # Notice ORM 객체 생성(= DB에 들어갈 한 행)
                    url=item.url,                    # PK(또는 유니크 키)로 쓰는 URL 저장
                    title=item.title,                # 공지 제목 저장
                    date=item.date_iso,              # 공지 날짜 저장(YYYY-MM-DD 같은 ISO 문자열을 기대)
                    content=None                     # 본문은 아직 안 긁었거나 필요 없어서 None(추후 업데이트 가능)
                )
            )
            added_items.append(item)                 # 반환 결과에 포함시키기 위해 "추가된 NoticeItem" 목록에 기록

        db.commit()                                  # 지금까지의 DELETE/INSERT 변경사항을 DB에 확정 반영(트랜잭션 커밋)

    # 새 공지는 최신순으로 보여주기 위해 date 내림차순 정렬
    added_items.sort(                                # added_items 리스트를 그 자리(in-place)에서 정렬
        key=lambda x: x.date_iso,                    # 각 원소(NoticeItem)에서 정렬 기준 키를 뽑는 함수(람다): date_iso 기준
        reverse=True                                 # 내림차순(큰 값/나중 날짜가 먼저) 정렬
    )                                                # date_iso가 'YYYY-MM-DD' 형식이면 문자열 비교만으로 날짜 정렬이 잘 맞습니다

    return SyncResult(                                # 동기화 결과를 SyncResult dataclass로 묶어서 반환
        added=added_items,                            # 새로 추가된 공지 리스트
        removed_count=len(to_remove_urls),            # 삭제된 공지 개수(삭제 대상 URL 집합의 크기)
        total_now=len(current),                       # 현재 1페이지 공지 개수(크롤링 결과 길이)
    )
