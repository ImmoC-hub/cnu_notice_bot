from __future__ import annotations

import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse, urljoin

from bs4 import BeautifulSoup, Tag


_WS_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")


def normalize_whitespace(s: str) -> str:
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = _WS_RE.sub(" ", s)
    return s.strip()


def yy_mm_dd_to_iso(date_text: str) -> str:
    """
    (가정) 26.02.04 -> 2026-02-04 (2000+YY)
    """
    dt = normalize_whitespace(date_text)
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{2})", dt)
    if not m:
        return "1970-01-01"
    yy, mm, dd = m.group(1), m.group(2), m.group(3)
    yyyy = 2000 + int(yy)
    return f"{yyyy:04d}-{int(mm):02d}-{int(dd):02d}"


def iso_to_yyyy_mm_dd_dots(iso: str) -> str:
    # YYYY-MM-DD -> YYYY.MM.DD
    parts = iso.split("-")
    if len(parts) == 3:
        return f"{parts[0]}.{parts[1]}.{parts[2]}"
    return iso


def canonicalize_notice_url(list_url: str, href: str) -> str:
    """
    href: ?mode=view&articleNo=...&article.offset=0&articleLimit=10
    -> list_url + ?mode=view&articleNo=...
    """
    abs_url = urljoin(list_url, href)
    u = urlparse(abs_url)
    qs = parse_qs(u.query)

    mode = (qs.get("mode", ["view"])[0] or "view").strip()
    article_no = (qs.get("articleNo", [""])[0] or "").strip()
    # mode와 articleNo만 유지 (가정)
    new_qs = {"mode": mode}
    if article_no:
        new_qs["articleNo"] = article_no

    new_query = urlencode(new_qs, doseq=False)
    return urlunparse((u.scheme, u.netloc, u.path, "", new_query, ""))


def table_to_tsv(table: Tag) -> str:
    lines: list[str] = []
    for tr in table.find_all("tr"):
        cells = tr.find_all(["th", "td"])
        row = [normalize_whitespace(c.get_text(" ", strip=True)) for c in cells]
        if row and any(row):
            lines.append("\t".join(row))
    return "\n".join(lines).strip()


def html_fragment_to_text_with_links(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    # 스크립트/스타일 제거
    for t in soup.select("script, style, noscript"):
        t.decompose()

    # 표를 TSV로 치환
    for tbl in soup.find_all("table"):
        tsv = table_to_tsv(tbl)
        replacement = soup.new_string("\n[표]\n" + (tsv if tsv else "") + "\n")
        tbl.replace_with(replacement)

    # 링크를 "텍스트 (URL)" 형태로 유지 (요구사항: 하이퍼링크 유지)
    for a in soup.find_all("a"):
        href = (a.get("href") or "").strip()
        if href:
            abs_href = urljoin(base_url, href)
            text = normalize_whitespace(a.get_text(" ", strip=True))
            if text and text != abs_href:
                a.replace_with(soup.new_string(f"{text} ({abs_href})"))
            else:
                a.replace_with(soup.new_string(abs_href))
        else:
            a.unwrap()

    # 줄바꿈 보존
    for br in soup.find_all("br"):
        br.replace_with("\n")

    text = soup.get_text("\n", strip=True)
    text = normalize_whitespace(text)
    text = text.replace(" \n", "\n").replace("\n ", "\n")
    text = _BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def split_discord_messages(text: str, limit: int = 2000) -> list[str]:
    """
    2000자 제한 대응: 문단/줄 단위로 최대한 자연스럽게 분할.
    """
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    buf: list[str] = []
    cur = 0

    # 우선 줄 단위로 쪼갬
    for line in text.split("\n"):
        piece = line + "\n"
        if cur + len(piece) > limit:
            if buf:
                chunks.append("".join(buf).rstrip())
                buf = []
                cur = 0

            # 한 줄이 limit를 넘으면 강제 분할
            while len(piece) > limit:
                chunks.append(piece[:limit])
                piece = piece[limit:]
            buf.append(piece)
            cur += len(piece)
        else:
            buf.append(piece)
            cur += len(piece)

    if buf:
        chunks.append("".join(buf).rstrip())

    # 빈 청크 제거
    return [c for c in chunks if c.strip()]
