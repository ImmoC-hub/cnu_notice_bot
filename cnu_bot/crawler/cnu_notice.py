import re  # 정규표현식(패턴 매칭) 사용
from dataclasses import dataclass  # 간단한 데이터 컨테이너(dataclass) 만들기

import requests  # HTTP 요청 라이브러리
from bs4 import BeautifulSoup  # HTML 파싱 라이브러리(BeautifulSoup)

from cnu_bot.utils.text import (  # 텍스트/URL 처리 유틸 함수들 import
    canonicalize_notice_url,  # 상대경로/쿼리 등을 포함한 href를 "정규화된 공지 URL"로 만드는 함수
    yy_mm_dd_to_iso,  # '26.02.04' 같은 YY.MM.DD를 '2026-02-04'로 바꾸는 함수
    html_fragment_to_text_with_links,  # HTML 조각을 텍스트로 변환하되 링크를 보존하는 함수
    normalize_whitespace,  # 공백/개행을 정리해서 문자열을 깔끔하게 만드는 함수
)


@dataclass(frozen=True)  # 불변 dataclass: 생성 후 필드 수정 불가(안전하게 다루기 좋음)
class NoticeItem:  # 목록(리스트 페이지)에서 얻는 "간단한" 공지 정보
    url: str  # 공지 상세 페이지 URL
    title: str  # 공지 제목
    date: str  # 등록일(ISO 문자열) 예: 'YYYY-MM-DD'


@dataclass(frozen=True)  # 불변 dataclass
class NoticeDetail:  # 상세 페이지에서 얻는 "본문 포함" 공지 정보
    url: str  # 공지 상세 페이지 URL
    title: str  # 공지 제목
    date: str  # 등록일(ISO 문자열)
    content_text: str  # 공지 본문(HTML -> 텍스트 변환 결과)


def _date_text_to_iso(text: str) -> str | None:  # 다양한 날짜 표기에서 ISO(YYYY-MM-DD)로 변환(실패 시 None)
    t = normalize_whitespace(text)  # 공백/개행 정리해서 패턴 매칭 안정성 높임

    m = _DATE_YYYY_RE.search(t)  # 'YYYY.MM.DD' 같은 4자리 연도 패턴을 찾음(정규식 객체 필요)
    if m:  # 4자리 연도 패턴이 매칭되면
        yyyy = int(m.group(1))  # 연도(YYYY) 그룹 추출
        mm = int(m.group(2))  # 월(MM) 그룹 추출
        dd = int(m.group(3))  # 일(DD) 그룹 추출
        if 1 <= mm <= 12 and 1 <= dd <= 31:  # 아주 기본적인 월/일 범위 검증
            return f"{yyyy:04d}-{mm:02d}-{dd:02d}"  # ISO 포맷으로 반환(0-padding 포함)

    m = _DATE_YY_RE.search(t)  # 'YY.MM.DD' 같은 2자리 연도 패턴을 찾음(정규식 객체 필요)
    if m:  # 2자리 연도 패턴이 매칭되면
        yy = int(m.group(1))  # 연도(YY) 그룹 추출
        mm = int(m.group(2))  # 월(MM) 그룹 추출
        dd = int(m.group(3))  # 일(DD) 그룹 추출
        if 1 <= mm <= 12 and 1 <= dd <= 31:  # 기본 범위 검증
            # (가정) 2000+YY  # 2자리 연도를 2000년대라고 가정
            return f"{2000 + yy:04d}-{mm:02d}-{dd:02d}"  # ISO 포맷으로 반환

    return None  # 어떤 패턴에도 매칭되지 않거나 검증 실패면 변환 불가


def _extract_date_iso(soup: BeautifulSoup) -> str:  # 상세 HTML에서 등록일(날짜)을 찾아 ISO로 반환(못 찾으면 오류 문구)
    """
    
    """  # TODO: 여기에 함수 목적/전략을 설명하면 유지보수에 도움 됨

    label_markers = ("등록일")  # 날짜가 있을 법한 라벨(키워드) 목록(문자열/튜플)

    s = soup.select_one('table[summary]')  # summary 속성 가진 table 하나 선택(현재 코드에선 s를 사용하지 않음)

    # '등록일' 텍스트 주변(부모/형제)에서 찾기  # 등록일이 표 형태로 나오면 근처 텍스트에 날짜가 섞여 있을 가능성이 큼
    for marker in label_markers:  # 여러 키워드를 지원하려고 루프(현재는 "등록일"만 있음)
        for s in soup.find_all(string=re.compile(re.escape(marker))):  # 문서 전체에서 marker가 포함된 텍스트 노드를 찾음
            # 너무 넓은 노드는 제외(문서 전체 text 등)  # 잘못 잡힌 텍스트 노드(너무 큰 컨테이너) 방지 의도
            parent = getattr(s, "parent", None)  # 해당 텍스트 노드의 부모 태그를 안전하게 얻음
            candidates: list[str] = []  # 날짜 추출을 시도할 후보 문자열들을 모아둘 리스트
            if parent is not None:  # 부모가 있으면(보통 있음)
                candidates.append(parent.get_text(" ", strip=True))  # 부모 태그의 텍스트를 후보로 추가
                if getattr(parent, "parent", None) is not None:  # 부모의 부모(조부모)가 있으면
                    candidates.append(parent.parent.get_text(" ", strip=True))  # 더 넓은 범위 텍스트도 후보로 추가
                # 다음 형제에 날짜가 오는 케이스 대응  # '등록일' 라벨과 값이 다른 td에 있을 때를 대비
                sib = parent.find_next_sibling()  # 부모의 다음 형제 태그를 찾음
                if sib is not None:  # 형제가 있으면
                    candidates.append(sib.get_text(" ", strip=True))  # 형제 텍스트도 후보로 추가

            for c in candidates:  # 모아둔 후보 문자열 각각에서
                iso = _date_text_to_iso(c)  # 날짜 패턴을 찾아 ISO로 변환 시도
                if iso:  # 변환 성공하면
                    return iso  # 바로 반환(가장 먼저 찾은 날짜를 채택)
    return "날짜 크롤링 오류 발생"  # 끝까지 못 찾으면 오류 문구 반환(호출부에서 처리 필요)


def _requests_session() -> requests.Session:  # 공통 설정(User-Agent 등)을 가진 requests 세션 생성
    s = requests.Session()  # 연결 재사용(keep-alive) 등 성능/안정성 위해 Session 사용
    s.headers.update({  # 기본 헤더 설정(차단 방지/식별 목적)
        "User-Agent": "Mozilla/5.0 (compatible; CNU-NoticeBot/1.0; +https://computer.cnu.ac.kr/)",  # 봇 UA 문자열
    })  # headers.update 끝
    return s  # 설정된 세션 반환


def fetch_page1_list(list_url: str, session: requests.Session | None = None, timeout: int = 15) -> list[NoticeItem]:  # 공지 1페이지 목록을 파싱해 리스트 반환
    sess = session or _requests_session()  # 세션이 주어지면 사용, 아니면 새로 생성(테스트/재사용 용이)
    r = sess.get(list_url, timeout=timeout)  # 목록 페이지 GET 요청(타임아웃 설정)
    r.raise_for_status()  # 4xx/5xx면 예외 발생시켜 상위에서 처리하도록 함

    soup = BeautifulSoup(r.text, "lxml")  # HTML 문자열을 lxml 파서로 파싱(빠르고 견고)

    table = soup.select_one("table.board-table")  # 공지 목록 테이블 선택(CSS 선택자)
    if not table:  # 테이블이 없으면(페이지 구조 변경/차단 등)
        raise RuntimeError("공지 목록 테이블(board-table)을 찾지 못했습니다.")  # 명시적 에러로 빠르게 실패

    items: list[NoticeItem] = []  # 결과 NoticeItem 리스트 초기화
    for tr in table.select("tbody tr"):  # 테이블 바디의 각 행(tr)이 공지 1개라고 가정
        a = tr.select_one("td.b-td-left a[href]")  # 제목 링크가 들어있는 a 태그를 찾음
        if not a:  # 링크 없으면(공지 행이 아닌 공백/공지 없음 행 등)
            continue  # 스킵

        href = a.get("href", "")  # 링크의 href(상대경로일 수 있음) 추출
        url = canonicalize_notice_url(list_url, href)  # list_url 기준으로 절대 URL/정규화된 공지 URL 생성

        title = normalize_whitespace(a.get_text(" ", strip=True))  # 링크 텍스트(제목) 추출 후 공백 정리
        tds = tr.find_all("td")  # 행 안의 모든 td 셀을 리스트로 가져옴
        if len(tds) < 2:  # 날짜 칼럼이 있다고 가정하므로 최소 길이 체크
            continue  # 형식이 예상과 다르면 스킵

        # (가정) 마지막 td=조회수, 그 앞=등록일  # 목록 테이블 칼럼 배치 가정(사이트 구조에 의존)
        date_raw = normalize_whitespace(tds[-2].get_text(" ", strip=True))  # 뒤에서 2번째 td 텍스트를 날짜로 추정
        date_iso = yy_mm_dd_to_iso(date_raw)  # YY.MM.DD 형식을 ISO로 변환

        items.append(NoticeItem(url=url, title=title, date_iso=date_iso))  # NoticeItem 객체로 만들고 결과 리스트에 추가

    return items  # 파싱된 공지 목록 반환


def _extract_title_from_html_title_tag(soup: BeautifulSoup) -> str:  # <title> 태그에서 공지 제목을 뽑아내기
    t = soup.title.get_text(" ", strip=True) if soup.title else ""  # title 태그 텍스트 얻기(없으면 빈 문자열)
    t = normalize_whitespace(t)  # 공백/개행 정리
    # title 예: "... 게시판읽기 ( [수강신청-신입생] ... ) | ..."  # 사이트 title 형식에 대한 힌트
    m = re.search(r"게시판읽기\s*\(\s*(.*?)\s*\)\s*\|", t)  # '게시판읽기 ( ... ) |' 사이를 캡처
    if m:  # 패턴이 맞으면
        return normalize_whitespace(m.group(1))  # 괄호 안의 실제 제목만 깔끔하게 반환
    return t  # 패턴이 안 맞으면 title 전체를 반환(최후 fallback)


_PREV_NEXT_KEYWORDS = (  # 상세 페이지에서 '이전글/다음글' 네비게이션을 찾기 위한 키워드들
    "이전글",  # 이전글
    "다음글",  # 다음글
    "이전 글",  # 띄어쓰기 버전
    "다음 글",  # 띄어쓰기 버전
)

_LIST_NAV_KEYWORDS = (  # 상세 페이지에서 '목록' 버튼/링크 텍스트를 찾기 위한 키워드들
    "목록",  # 목록
    "목록보기",  # 목록보기
    "목록으로",  # 목록으로
    "목록으로 돌아가기",  # 목록으로 돌아가기
)

_VIEW_META_MARKERS = (  # 제목 아래 메타 정보 표(조회수/작성자/연락처 등)를 판별하기 위한 단서 텍스트
    "조회수",  # 조회수
    "조회",  # 조회(축약)
    "작성자",  # 작성자
    "담당자",  # 담당자
    "등록일",  # 등록일
    "이메일",  # 이메일
    "e-mail",  # 영문 표기
    "email",  # 영문 표기
    "전화",  # 전화
    "연락처",  # 연락처
    "부서",  # 부서
)


def _looks_like_view_meta_table(table_text: str) -> bool:  # 주어진 텍스트가 "메타 정보 표"인지 휴리스틱으로 판별
    text = normalize_whitespace(table_text).lower()  # 비교를 쉽게 하기 위해 공백 정리 + 소문자화
    hits = sum(1 for m in _VIEW_META_MARKERS if m in text)  # 메타 마커가 몇 개 포함되는지 카운트
    primary_markers = ("조회수", "작성자", "담당자", "이메일", "e-mail", "email")  # 핵심 마커(이게 있으면 메타일 확률 ↑)
    primary_hits = sum(1 for m in primary_markers if m in text)  # 핵심 마커 포함 개수
    if primary_hits >= 1 and hits >= 2:  # 핵심 마커 1개 이상 + 전체 마커 2개 이상이면 메타 표로 판단
        return True  # 메타 표로 본다
    # (가정) 조회수만 있어도 짧고 키/값 형태면 메타일 가능성이 큼  # 간단한 메타 표도 잡기 위한 보조 규칙
    if "조회수" in text and len(text) <= 120:  # '조회수' 포함 + 텍스트 길이가 짧으면
        return True  # 메타 표로 본다
    return False  # 그 외엔 메타 표로 보지 않음


def _strip_prev_next_and_meta(html: str) -> str:  # 본문 HTML에서 '이전/다음/목록/메타표' 등 불필요 요소 제거
    """
    공지 본문에서 '이전/다음 글' 네비게이션, '목록' 네비게이션, 제목 하단 메타(조회수/작성자/이메일 등) 표를 제거.
    """  # 함수 목적 설명(문서화)
    frag = BeautifulSoup(html, "lxml")  # HTML 조각을 파싱(전체 문서가 아니어도 됨)
    root = frag.body or frag  # body가 있으면 body를 루트로, 없으면 문서 자체를 루트로 사용

    # 제목 하단 메타 표 제거  # 메타 표는 본문 내용이 아니라서 제거 대상
    for tbl in list(root.find_all("table")):  # 루트 아래 모든 table 순회
        if _looks_like_view_meta_table(tbl.get_text(" ", strip=True)):  # table 텍스트가 메타 표처럼 보이면
            tbl.decompose()  # 해당 table을 DOM에서 완전히 제거

    # 이전/다음 글 영역 제거: 키워드 + 링크(공지 articleNo) 조합을 우선 사용  # 잘못 삭제를 줄이기 위한 조건 조합
    for tag in list(root.find_all(["table", "tr", "div", "ul", "li", "section", "article", "p"])):  # 네비가 있을 법한 태그들 검사
        text = normalize_whitespace(tag.get_text(" ", strip=True))  # 태그 내부 텍스트를 정리해서 얻음
        if not text:  # 텍스트가 비어 있으면
            continue  # 스킵
        if not any(k in text for k in _PREV_NEXT_KEYWORDS):  # '이전/다음' 관련 키워드가 없으면
            continue  # 스킵

        has_link = False  # 이전/다음 링크가 실제로 있는지 플래그
        for a in tag.find_all("a", href=True):  # 해당 영역 내 링크들을 조사
            href = a.get("href") or ""  # href 안전하게 추출
            if "articleNo=" in href or "mode=view" in href:  # 공지 상세 링크처럼 보이는 패턴이면
                has_link = True  # 링크가 있다고 표시
                break  # 더 볼 필요 없음
        if has_link:  # 키워드도 있고 공지 링크도 있으면(이전/다음 네비일 확률 큼)
            tag.decompose()  # 해당 영역 제거

    # '목록' 버튼/링크 제거  # 목록 네비도 본문이 아니라 제거
    for el in list(root.find_all(["a", "button"])):  # a 또는 button 요소 대상으로
        text = normalize_whitespace(el.get_text(" ", strip=True))  # 버튼/링크 표시 텍스트를 정리
        if not text:  # 텍스트 없으면
            continue  # 스킵
        if text not in _LIST_NAV_KEYWORDS:  # 텍스트가 목록 키워드들 중 하나가 아니면
            continue  # 스킵

        href = ""  # 링크 URL 초기화
        if el.name == "a":  # 링크(a)인 경우에만
            href = (el.get("href") or "").strip()  # href를 추출

        # list로 돌아가는 링크 형태를 우선 타겟팅 (mode=list, offset/limit 등)  # 목록 링크로 보이는지 판별
        looks_like_list_link = (  # 목록 링크의 쿼리 파라미터 패턴들
            "mode=list" in href  # 목록 모드
            or "article.offset" in href  # offset 파라미터
            or "articleLimit" in href  # limit 파라미터
            or "pageIndex" in href  # 페이지 인덱스
        )  # 판별식 끝
        if el.name == "button" or looks_like_list_link or not href:  # 버튼이거나 목록 링크 같거나 href가 없으면 제거
            # 링크만 제거하면 주변 잡다한 문구가 남는 경우가 있어, 가능하면 "버튼만 있는 래퍼"를 제거  # 깔끔한 제거를 위한 컨테이너 탐색
            container = el  # 기본은 요소 자체를 제거 대상으로
            for parent in el.parents:  # 상위 부모들을 거슬러 올라가며
                if getattr(parent, "name", None) in {"div", "p", "li", "td", "span"}:  # 흔한 래퍼 태그만 대상으로
                    container_text = normalize_whitespace(parent.get_text(" ", strip=True))  # 부모 전체 텍스트
                    if container_text == text:  # 부모가 버튼/링크 텍스트만 담고 있으면
                        container = parent  # 부모를 제거 대상으로 승격(더 깔끔하게)
                        break  # 더 볼 필요 없음
            container.decompose()  # 최종 컨테이너를 DOM에서 제거

    # body 래퍼 제거(가능하면)  # 반환 문자열에서 <body> 자체를 빼고 내부만 반환하려는 처리
    if root is frag.body:  # 루트가 body였으면
        return "".join(str(c) for c in frag.body.contents)  # body의 자식 노드들만 문자열로 이어 붙여 반환
    return str(root)  # 아니면 루트 전체를 문자열로 반환


def _pick_content_root(soup: BeautifulSoup) -> str:  # 상세 페이지에서 "본문으로 보이는 영역"을 골라 HTML로 반환
    # 후보 셀렉터 (가정) — 앞쪽(구체적인) 셀렉터를 우선한다.  # 사이트 구조가 바뀌어도 어느 정도 대응하려는 전략
    selectors: list[tuple[str, int]] = [  # (CSS 선택자, 최소 텍스트 길이) 목록
        (".fr-view", 80),  # 흔한 본문 컨테이너 후보 + 최소 길이 조건
        ("#jwxe_main_content .fr-view", 80),  # 특정 루트 아래 fr-view
        (".bn-view-common01-box", 120),  # 다른 템플릿의 본문 박스 후보
        (".board-view", 120),  # 다른 템플릿 후보
        ("#jwxe_main_content", 200),  # 최후에 가까운 큰 컨테이너 후보
    ]  # 후보 목록 끝

    for sel, min_len in selectors:  # 후보를 순서대로 시도(구체적인 것부터)
        best_node = None  # 해당 셀렉터로 잡힌 노드 중 "가장 본문 같아 보이는" 노드
        best_len = -1  # 현재까지의 최대 텍스트 길이
        for node in soup.select(sel):  # 해당 셀렉터로 매칭되는 모든 노드 순회
            length = len(node.get_text(" ", strip=True))  # 노드 텍스트 길이(본문일수록 길 가능성 ↑)
            if length > best_len:  # 더 긴 노드를 찾으면
                best_len = length  # 최대 길이 갱신
                best_node = node  # 최적 노드 갱신
        if best_node is not None and best_len >= min_len:  # 유효한 노드를 찾았고 최소 길이 조건도 만족하면
            return _strip_prev_next_and_meta(str(best_node))  # 해당 노드 HTML에서 불필요 요소 제거 후 반환

    # 최후 fallback: body  # 위 후보로 본문을 못 고르면 문서 body 전체를 대상으로
    body = soup.body  # body 태그 가져오기
    return _strip_prev_next_and_meta(str(body) if body else str(soup))  # body가 없으면 soup 전체를 문자열로 처리


def fetch_notice_detail(url: str, session: requests.Session | None = None, timeout: int = 15) -> NoticeDetail:  # 공지 상세 페이지를 가져와 제목/날짜/본문 텍스트를 추출
    sess = session or _requests_session()  # 세션 재사용(없으면 새로 생성)
    r = sess.get(url, timeout=timeout)  # 상세 페이지 GET 요청
    r.raise_for_status()  # HTTP 오류면 예외 발생

    soup = BeautifulSoup(r.text, "lxml")  # 상세 HTML 파싱

    title = _extract_title_from_html_title_tag(soup)  # <title> 태그 기반으로 제목 추출(사이트 템플릿 의존)

    date_iso = _extract_date_iso(soup)  # 상세 페이지에서 등록일 추출(근처 텍스트에서 패턴 탐색)

    content_html = _pick_content_root(soup)  # 본문으로 보이는 HTML 영역 선택 + 불필요 요소 제거
    content_text = html_fragment_to_text_with_links(content_html, base_url=url)  # HTML을 텍스트로 변환(링크는 보존)

    return NoticeDetail(url=url, title=title, date_iso=date_iso, content_text=content_text)  # NoticeDetail로 묶어 반환
