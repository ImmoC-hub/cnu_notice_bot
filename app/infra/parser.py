import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup

REMOVE_SELECTORS = [
    "header", "footer", "nav", "aside",
    ".menu", ".gnb", ".lnb", ".sidebar",
    ".breadcrumb", ".path", ".pagination",
    ".search", ".share", ".sns",
    ".b-pager-box", ".b-btn01", ".btn-wrap"
]

MAIN_SELECTORS = [
    "article",
    "main",
    "#jwxe_main_content",
    ".bn-view-common01-box",
    ".fr-view",
    ".content", ".contents",
]

# 문단/리스트/제목 위주로 텍스트 구성
BLOCK_TAGS = ["p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th"]
FALLBACK_TAGS = ["div", "section", "article", "td"]

def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def extract_text(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    # 1) 스크립트/스타일 제거
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # 2) 공통 제거 영역
    for sel in REMOVE_SELECTORS:
        for tag in soup.select(sel):
            tag.decompose()

    # 3) 본문 영역 찾기
    mains = []
    for sel in MAIN_SELECTORS:
        found = soup.select(sel)
        found = [x for x in found if x.get_text(strip=True)]
        if found:
            mains = found
            break

    # 4) fallback
    if not mains:
        candidates = soup.select("article, main, section, div, td")
        candidates = [c for c in candidates if c.get_text(strip=True)]
        candidates.sort(key=lambda x: len(x.get_text(" ", strip=True)), reverse=True)
        mains = candidates[:3] if candidates else [soup]

    # 5) 링크 처리
    for node in mains:
        for a in node.select("a[href]"):
            href = urljoin(base_url, a.get("href", ""))
            anchor = a.get_text(" ", strip=True)
            a.replace_with(f"{anchor} ({href})" if anchor else href)

    # 6) 문단 단위 추출
    parts = []
    for node in mains:
        blocks = node.find_all(BLOCK_TAGS)
        if not blocks:
            blocks = node.find_all(FALLBACK_TAGS)

        for b in blocks:
            t = b.get_text(" ", strip=True)
            if t:
                parts.append(t)

    # 7) 연속 중복 제거
    deduped = []
    for p in parts:
        if not deduped or p != deduped[-1]:
            deduped.append(p)

    text = "\n\n".join(deduped) if deduped else soup.get_text(" ", strip=True)
    return clean_text(text)
