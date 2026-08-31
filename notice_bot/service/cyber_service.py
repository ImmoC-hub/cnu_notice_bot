"""사이버캠퍼스 공지 서비스.

수강 과목 공지는 '내 계정'에 딸린 개인 정보라 워크스페이스 구독 대상으로 두지 않는다.
notices_service와 같은 신규 판별(DB diff)만 재사용하고, 발송은 .env에 적어둔
채널(CYBER_NOTICE_CHANNEL_ID / 과제는 CYBER_HOMEWORK_CHANNEL_ID)로만 한다.
"""

from __future__ import annotations

from data import cyber_crawler, db_manager
from data.cyber_crawler import CyberClient, CyberError
from config import settings
from models import Notice
from service import llm_service

SITE_NAME = "사이버캠퍼스"
HOMEWORK_SITE_NAME = "사이버캠퍼스 과제"
# Notice.site_url은 '이 공지가 어느 목록 소속인가'의 식별자로만 쓰이므로,
# 실제 크롤링 주소가 아니라 고정 키를 쓴다. (sites 테이블에는 등록하지 않는다)
# 공지와 과제는 받는 곳이 다를 수 있어 신규 판별도 각각 따로 한다.
SITE_URL = f"{cyber_crawler.LMS_URL}/std/notice"
HOMEWORK_SITE_URL = f"{cyber_crawler.LMS_URL}/std/task"

_client: CyberClient | None = None


def is_enabled() -> bool:
    return bool(
        settings.cyber_enabled
        and settings.cyber_user_id
        and settings.cyber_password
    )


def get_client() -> CyberClient:
    """세션을 재사용하기 위해 클라이언트 하나를 계속 들고 있는다."""
    global _client
    if _client is None:
        _client = CyberClient(
            settings.cyber_user_id,
            settings.cyber_password,
            use_cnu_auth=settings.cyber_use_cnu_auth,
        )
    return _client


def is_cyber_notice(notice: Notice) -> bool:
    return notice.site_url == SITE_URL


def get_message() -> list[Notice]:
    """새로 올라온 사이버캠퍼스 공지를 본문/요약까지 채워서 돌려준다.

    notices_service.get_message()의 사이버캠퍼스판. 실패 시 CyberError를 던진다.
    """

    def prepare(notice: Notice) -> None:
        fill_content(notice)
        llm_service.summarize_notice(notice)

    return _get_new(SITE_URL, _collect_notices, prepare, label="공지")


def get_homework_message() -> list[Notice]:
    """새로 올라온 사이버캠퍼스 과제를 돌려준다.

    과제는 제목/제출 기간/안내문이 목록 응답에 다 들어 있어서 본문을 따로
    받아올 필요가 없고, 안내문이 짧아 LLM 요약도 하지 않는다.
    """
    return _get_new(HOMEWORK_SITE_URL, _collect_homeworks, None, label="과제")


def _get_new(
    site_url: str,
    collect,
    prepare,
    *,
    label: str,
) -> list[Notice]:
    """목록을 모아 DB와 비교하고, 새로 올라온 것만 발송할 수 있게 다듬는다."""
    if not is_enabled():
        raise CyberError(
            "사이버캠퍼스 기능이 꺼져 있습니다. .env의 CYBER_ENABLED / 계정 설정을 확인해주세요."
        )

    current = collect(get_client())

    # 첫 실행이면 지금까지 쌓인 것이 전부 '새 항목'으로 잡힌다.
    # 수십 건이 한꺼번에 DM으로 쏟아지는 걸 막기 위해 처음 한 번은 기록만 남긴다.
    first_run = db_manager.count_notices(site_url) == 0

    new_notices = db_manager.get_new(site_url, current)

    if first_run:
        print(f"[사이버캠퍼스] 첫 실행 — 기존 {label} {len(new_notices)}건을 발송 없이 기록했습니다.")
        return []

    if not new_notices:
        print(f"[사이버캠퍼스] 새로운 {label}가 없습니다..")
        return []

    new_notices.sort(key=lambda n: n.date)

    if prepare is not None:
        for notice in new_notices:
            prepare(notice)

    return new_notices


def _collect_notices(client: CyberClient) -> list[Notice]:
    """현재 학기 수강 과목 공지 + 알림마당 전체 공지를 한 목록으로 모은다."""

    def fetch(course: dict) -> list[Notice]:
        items = client.get_course_notices(course, limit=settings.cyber_list_limit)
        return _to_notices(items, is_course=True)

    current, failed = _collect_by_course(client, fetch, label="공지")

    try:
        agenda = client.get_agenda_notices(limit=settings.cyber_list_limit)
    except CyberError as exc:
        print(f"[사이버캠퍼스] 알림마당 공지 조회 실패: {exc}")
        failed.append("알림마당")
    else:
        current.extend(_to_notices(agenda, is_course=False))

    _fail_if_partial(failed)
    return current


def _collect_homeworks(client: CyberClient) -> list[Notice]:
    """현재 학기 수강 과목의 과제를 한 목록으로 모은다. (알림마당에는 과제가 없다)"""

    def fetch(course: dict) -> list[Notice]:
        return _to_homework_notices(client.get_course_homeworks(course))

    current, failed = _collect_by_course(client, fetch, label="과제")

    _fail_if_partial(failed)
    return current


def _collect_by_course(
    client: CyberClient, fetch, *, label: str
) -> tuple[list[Notice], list[str]]:
    """수강 과목을 훑어 fetch가 돌려주는 목록을 합친다. 실패한 과목 이름도 같이 돌려준다."""
    term_year, term_cd = client.get_current_term()
    courses = client.get_my_courses(term_year, term_cd)
    print(f"[사이버캠퍼스] {term_year}-{term_cd} 수강 과목 {len(courses)}개")

    current: list[Notice] = []
    failed: list[str] = []

    for course in courses:
        try:
            current.extend(fetch(course))
        except CyberError as exc:
            print(f"[사이버캠퍼스] '{course.get('course_nm')}' {label} 조회 실패: {exc}")
            failed.append(str(course.get("course_nm")))

    return current, failed


def _fail_if_partial(failed: list[str]) -> None:
    """목록 비교(get_new)는 '이번에 안 보인 항목'을 DB에서 지운다.

    일부만 실패한 채로 비교하면 그 항목들이 지워졌다가 다음 번에 새 것으로
    잡혀 같은 알림이 두 번 가므로, 하나라도 실패하면 이번 회차를 통째로 건너뛴다.
    """
    if failed:
        raise CyberError(
            f"일부 목록({', '.join(failed)})을 가져오지 못해 이번 확인을 건너뜁니다."
        )


def _to_notices(items: list[dict], *, is_course: bool) -> list[Notice]:
    notices = []
    for item in items:
        no = item.get("boarditem_no")
        if not no:
            continue
        notices.append(
            Notice(
                site_url=SITE_URL,
                url=cyber_crawler.notice_detail_url(no, is_course=is_course),
                title=cyber_crawler.pick_title(item),
                date=cyber_crawler.pick_date(item),
            )
        )
    return notices


def _to_homework_notices(homeworks: list[dict]) -> list[Notice]:
    """과제를 공지와 같은 Notice 모양으로 바꾼다. (발송 경로를 그대로 재사용하려고)"""
    notices = []
    for homework in homeworks:
        no = homework.get("report_no")
        if not no:
            continue
        notice = Notice(
            site_url=HOMEWORK_SITE_URL,
            url=cyber_crawler.homework_detail_url(no),
            title=cyber_crawler.homework_title(homework),
            date=cyber_crawler.homework_date(homework),
        )
        # 본문은 목록에 이미 들어 있어서 따로 받아올 필요가 없다.
        notice.content = cyber_crawler.homework_body(homework)
        notice.images = []
        notices.append(notice)
    return notices


def fill_content(notice: Notice) -> Notice:
    """공지 본문을 채운다. (DB에서 꺼낸 공지에도 쓸 수 있게 URL만 보고 판단한다)"""
    try:
        notice.content = get_client().get_notice_content(
            cyber_crawler.boarditem_no_from_url(notice.url),
            is_course=cyber_crawler.is_course_notice_url(notice.url),
        )
    except CyberError as exc:
        print(f"[사이버캠퍼스] 본문 조회 실패: {exc}")
        notice.content = ""

    notice.images = []
    return notice
