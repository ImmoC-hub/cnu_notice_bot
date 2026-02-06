import re
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup

from cnu_bot.utils.text import (
    canonicalize_notice_url,
    yy_mm_dd_to_iso,
    html_fragment_to_text_with_links,
    normalize_whitespace,
)


@dataclass(frozen=True)
class NoticeItem:
    url: str
    title: str
    date_iso: str  # YYYY-MM-DD


@dataclass(frozen=True)
class NoticeDetail:
    url: str
    title: str
    date_iso: str
    content_text: str


_DATE_YYYY_RE = re.compile(r"\b(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})\b")
_DATE_YY_RE = re.compile(r"\b(\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})\b")


def _date_text_to_iso(text: str) -> str | None:
    t = normalize_whitespace(text)

    m = _DATE_YYYY_RE.search(t)
    if m:
        yyyy = int(m.group(1))
        mm = int(m.group(2))
        dd = int(m.group(3))
        if 1 <= mm <= 12 and 1 <= dd <= 31:
            return f"{yyyy:04d}-{mm:02d}-{dd:02d}"

    m = _DATE_YY_RE.search(t)
    if m:
        yy = int(m.group(1))
        mm = int(m.group(2))
        dd = int(m.group(3))
        if 1 <= mm <= 12 and 1 <= dd <= 31:
            # (가정) 2000+YY
            return f"{2000 + yy:04d}-{mm:02d}-{dd:02d}"

    return None


def _extract_date_iso(soup: BeautifulSoup) -> str:
    """
    공지 상세 페이지에서 등록일/작성일을 최대한 안정적으로 추출한다.
    - 우선순위: 메타 테이블의 '등록일' 행 -> '등록일/작성일' 주변 텍스트 -> 페이지 전체 텍스트
    """
    label_markers = ("등록일", "작성일", "게시일", "작성일자")

    # 1) 메타 테이블(조회수/작성자 등)에서 '등록일' 행 찾기
    for tbl in soup.find_all("table"):
        if not _looks_like_view_meta_table(tbl.get_text(" ", strip=True)):
            continue
        for tr in tbl.find_all("tr"):
            cells = tr.find_all(["th", "td"])
            if len(cells) < 2:
                continue
            head = normalize_whitespace(cells[0].get_text(" ", strip=True))
            if not head:
                continue
            if any(m in head for m in label_markers):
                iso = _date_text_to_iso(cells[1].get_text(" ", strip=True))
                if iso:
                    return iso
        # 테이블 전체 텍스트에서도 fallback
        iso = _date_text_to_iso(tbl.get_text(" ", strip=True))
        if iso:
            return iso

    # 2) '등록일' 텍스트 주변(부모/형제)에서 찾기
    for marker in label_markers:
        for s in soup.find_all(string=re.compile(re.escape(marker))):
            # 너무 넓은 노드는 제외(문서 전체 text 등)
            parent = getattr(s, "parent", None)
            candidates: list[str] = []
            if parent is not None:
                candidates.append(parent.get_text(" ", strip=True))
                if getattr(parent, "parent", None) is not None:
                    candidates.append(parent.parent.get_text(" ", strip=True))
                # 다음 형제에 날짜가 오는 케이스 대응
                sib = parent.find_next_sibling()
                if sib is not None:
                    candidates.append(sib.get_text(" ", strip=True))

            for c in candidates:
                iso = _date_text_to_iso(c)
                if iso:
                    return iso

    # 3) 최후 fallback: 페이지 전체 텍스트에서 첫 날짜 패턴
    page_text = soup.get_text(" ", strip=True)
    iso = _date_text_to_iso(page_text)
    if iso:
        return iso

    return "1970-01-01"


def _requests_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; CNU-NoticeBot/1.0; +https://computer.cnu.ac.kr/)",
    })
    return s


def fetch_page1_list(list_url: str, session: requests.Session | None = None, timeout: int = 15) -> list[NoticeItem]:
    sess = session or _requests_session()
    r = sess.get(list_url, timeout=timeout)
    r.raise_for_status()

    soup = BeautifulSoup(r.text, "lxml")

    table = soup.select_one("table.board-table")
    if not table:
        raise RuntimeError("공지 목록 테이블(board-table)을 찾지 못했습니다.")

    items: list[NoticeItem] = []
    for tr in table.select("tbody tr"):
        a = tr.select_one("td.b-td-left a[href]")
        if not a:
            continue

        href = a.get("href", "")
        url = canonicalize_notice_url(list_url, href)

        title = normalize_whitespace(a.get_text(" ", strip=True))
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue

        # (가정) 마지막 td=조회수, 그 앞=등록일
        date_raw = normalize_whitespace(tds[-2].get_text(" ", strip=True))
        date_iso = yy_mm_dd_to_iso(date_raw)

        items.append(NoticeItem(url=url, title=title, date_iso=date_iso))

    return items


def _extract_title_from_html_title_tag(soup: BeautifulSoup) -> str:
    t = soup.title.get_text(" ", strip=True) if soup.title else ""
    t = normalize_whitespace(t)
    # title 예: "... 게시판읽기 ( [수강신청-신입생] ... ) | ..."
    m = re.search(r"게시판읽기\s*\(\s*(.*?)\s*\)\s*\|", t)
    if m:
        return normalize_whitespace(m.group(1))
    return t


_PREV_NEXT_KEYWORDS = (
    "이전글",
    "다음글",
    "이전 글",
    "다음 글",
)

_LIST_NAV_KEYWORDS = (
    "목록",
    "목록보기",
    "목록으로",
    "목록으로 돌아가기",
)

_VIEW_META_MARKERS = (
    "조회수",
    "조회",
    "작성자",
    "담당자",
    "등록일",
    "이메일",
    "e-mail",
    "email",
    "전화",
    "연락처",
    "부서",
)


def _looks_like_view_meta_table(table_text: str) -> bool:
    text = normalize_whitespace(table_text).lower()
    hits = sum(1 for m in _VIEW_META_MARKERS if m in text)
    primary_markers = ("조회수", "작성자", "담당자", "이메일", "e-mail", "email")
    primary_hits = sum(1 for m in primary_markers if m in text)
    if primary_hits >= 1 and hits >= 2:
        return True
    # (가정) 조회수만 있어도 짧고 키/값 형태면 메타일 가능성이 큼
    if "조회수" in text and len(text) <= 120:
        return True
    return False


def _strip_prev_next_and_meta(html: str) -> str:
    """
    공지 본문에서 '이전/다음 글' 네비게이션, '목록' 네비게이션, 제목 하단 메타(조회수/작성자/이메일 등) 표를 제거.
    """
    frag = BeautifulSoup(html, "lxml")
    root = frag.body or frag

    # 제목 하단 메타 표 제거
    for tbl in list(root.find_all("table")):
        if _looks_like_view_meta_table(tbl.get_text(" ", strip=True)):
            tbl.decompose()

    # 이전/다음 글 영역 제거: 키워드 + 링크(공지 articleNo) 조합을 우선 사용
    for tag in list(root.find_all(["table", "tr", "div", "ul", "li", "section", "article", "p"])):
        text = normalize_whitespace(tag.get_text(" ", strip=True))
        if not text:
            continue
        if not any(k in text for k in _PREV_NEXT_KEYWORDS):
            continue

        has_link = False
        for a in tag.find_all("a", href=True):
            href = a.get("href") or ""
            if "articleNo=" in href or "mode=view" in href:
                has_link = True
                break
        if has_link:
            tag.decompose()

    # '목록' 버튼/링크 제거
    for el in list(root.find_all(["a", "button"])):
        text = normalize_whitespace(el.get_text(" ", strip=True))
        if not text:
            continue
        if text not in _LIST_NAV_KEYWORDS:
            continue

        href = ""
        if el.name == "a":
            href = (el.get("href") or "").strip()

        # list로 돌아가는 링크 형태를 우선 타겟팅 (mode=list, offset/limit 등)
        looks_like_list_link = (
            "mode=list" in href
            or "article.offset" in href
            or "articleLimit" in href
            or "pageIndex" in href
        )
        if el.name == "button" or looks_like_list_link or not href:
            # 링크만 제거하면 주변 잡다한 문구가 남는 경우가 있어, 가능하면 "버튼만 있는 래퍼"를 제거
            container = el
            for parent in el.parents:
                if getattr(parent, "name", None) in {"div", "p", "li", "td", "span"}:
                    container_text = normalize_whitespace(parent.get_text(" ", strip=True))
                    if container_text == text:
                        container = parent
                        break
            container.decompose()

    # body 래퍼 제거(가능하면)
    if root is frag.body:
        return "".join(str(c) for c in frag.body.contents)
    return str(root)


def _pick_content_root(soup: BeautifulSoup) -> str:
    # 후보 셀렉터 (가정) — 앞쪽(구체적인) 셀렉터를 우선한다.
    selectors: list[tuple[str, int]] = [
        (".fr-view", 80),
        ("#jwxe_main_content .fr-view", 80),
        (".bn-view-common01-box", 120),
        (".board-view", 120),
        ("#jwxe_main_content", 200),
    ]

    for sel, min_len in selectors:
        best_node = None
        best_len = -1
        for node in soup.select(sel):
            length = len(node.get_text(" ", strip=True))
            if length > best_len:
                best_len = length
                best_node = node
        if best_node is not None and best_len >= min_len:
            return _strip_prev_next_and_meta(str(best_node))

    # 최후 fallback: body
    body = soup.body
    return _strip_prev_next_and_meta(str(body) if body else str(soup))


def fetch_notice_detail(url: str, session: requests.Session | None = None, timeout: int = 15) -> NoticeDetail:
    sess = session or _requests_session()
    r = sess.get(url, timeout=timeout)
    r.raise_for_status()

    soup = BeautifulSoup(r.text, "lxml")

    title = _extract_title_from_html_title_tag(soup)

    date_iso = _extract_date_iso(soup)

    content_html = _pick_content_root(soup)
    content_text = html_fragment_to_text_with_links(content_html, base_url=url)

    return NoticeDetail(url=url, title=title, date_iso=date_iso, content_text=content_text)
