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

def extract_main_text(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    # 1) 스크립트/스타일 제거 (토큰 절약에 매우 큼)
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # 2) 공통 잡음 영역 제거
    for sel in REMOVE_SELECTORS:
        for tag in soup.select(sel):
            tag.decompose()

    # 3) 본문 영역 찾기 (우선순위 기반)
    main = None
    for sel in MAIN_SELECTORS:
        main = soup.select_one(sel)
        if main and main.get_text(strip=True):
            break

    # 4) 못 찾으면 전체에서 “가장 큰 텍스트 블록”을 본문으로 추정
    if not main:
        candidates = soup.select("article, main, section, div, td")
        main = max(candidates, key=lambda x: len(x.get_text(" ", strip=True)), default=soup)

    # 5) 링크는 텍스트만 남기고 url은 괄호로 붙이는 방식(선택)
    for a in main.select("a[href]"):
        href = urljoin(base_url, a.get("href", ""))
        anchor = a.get_text(" ", strip=True)
        a.replace_with(f"{anchor} ({href})" if anchor else href)

    text = main.get_text("\n", strip=True)
    return clean_text(text)