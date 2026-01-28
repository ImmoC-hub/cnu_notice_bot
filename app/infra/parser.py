import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup

REMOVE_SELECTORS = [
    "header", "footer", "nav", "aside",
    ".menu", ".gnb", ".lnb", ".sidebar",
    ".breadcrumb", ".path", ".pagination",
    ".search", ".share", ".sns",
]

MAIN_SELECTORS = [
    "article",
    "main",
    "#jwxe_main_content",
    ".bn-view-common01-box",
    ".fr-view",
    ".content", ".contents",
]

def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)      # 연속 공백 축약
    text = re.sub(r"\n{3,}", "\n\n", text)   # 과도한 줄바꿈 축약
    return text.strip()

def extract_text(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    # 1) 스크립트/스타일 제거
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # 2) 공통 잡음 영역 제거
    for sel in REMOVE_SELECTORS:
        for tag in soup.select(sel):
            tag.decompose()

    # 3) 본문 영역 찾기: "처음으로 유의미한 텍스트가 있는 선택자"의 모든 노드 채택
    mains: list = []
    for sel in MAIN_SELECTORS:
        found = soup.select(sel)  # ✅ 여러 개 가져오기
        found = [x for x in found if x.get_text(strip=True)]  # 빈 것 제거
        if found:
            mains = found
            break

    # 4) 그래도 못 찾으면 fallback (전체에서 큰 블록 몇 개)
    if not mains:
        candidates = soup.select("article, main, section, div, td")
        # 텍스트 길이 기준 상위 3개 정도만 합침 (너무 길어지는 것 방지)
        candidates = [c for c in candidates if c.get_text(strip=True)]
        candidates.sort(key=lambda x: len(x.get_text(" ", strip=True)), reverse=True)
        mains = candidates[:3] if candidates else [soup]

    # 5) 링크 처리: 여러 main 노드 각각에 대해 적용
    for node in mains:
        for a in node.select("a[href]"):
            href = urljoin(base_url, a.get("href", ""))
            anchor = a.get_text(" ", strip=True)
            a.replace_with(f"{anchor} ({href})" if anchor else href)

    # 6) 텍스트 합치기: 노드 사이를 빈 줄로 구분
    parts: list[str] = []
    for node in mains:
        t = node.get_text("\n", strip=True)
        if t:
            parts.append(t)

    text = "\n\n".join(parts)
    return clean_text(text)