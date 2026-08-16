from __future__ import annotations

import re

from bs4 import BeautifulSoup

from data import crawler, db_manager, llm_agent
from models import Site
from config import settings


def _infer_detail_url_template(
    list_html: str, detail_url: str
) -> tuple[str | None, str | None]:
    """목록 링크가 javascript:fn('키') 형태일 때 상세 URL 틀을 만든다.

    관리자가 넣어준 detail_url 안에서 목록에 등장한 키를 찾아 {id}로 바꾸는 방식이라,
    별도 입력 없이 자동으로 유추된다.
    반환값은 (템플릿, 에러메세지) 이며 둘 다 None이면 템플릿이 필요 없는 사이트다.
    """
    soup = BeautifulSoup(list_html, "lxml")

    js_keys: list[str] = []
    for a in soup.select("tbody tr a[href]"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith("#"):
            continue
        if not href.lower().startswith("javascript:"):
            # 평범한 href가 하나라도 있으면 기존 방식으로 충분하다.
            return None, None
        m = crawler.JS_HREF_ARG_RE.match(href)
        if m:
            js_keys.append(m.group(1))

    if not js_keys:
        return None, None

    for key in js_keys:
        pattern = rf"(?<![0-9A-Za-z]){re.escape(key)}(?![0-9A-Za-z])"
        if re.search(pattern, detail_url):
            return re.sub(pattern, "{id}", detail_url, count=1), None

    return None, (
        "목록의 링크가 `javascript:` 형태라서 상세 주소를 자동으로 만들 수 없습니다.\n"
        f"목록에 있는 게시글 키 예시: `{', '.join(js_keys[:3])}`\n"
        "이 키가 그대로 들어간 상세 페이지 주소를 detail_url로 넣어주세요. "
        "(브라우저에서 게시글을 연 뒤 주소창을 그대로 복사하면 됩니다)"
    )


def register_site(site_name: str, list_url: str, detail_url: str) -> tuple[bool, str]:
    if site_name in (settings.site_list or []):
        return False, f"**{site_name}**은(는) 이미 등록된 사이트입니다."

    print(f"[사이트등록] 목록 페이지 가져오는 중: {list_url}")
    print(f"[사이트등록] 상세 페이지 가져오는 중: {detail_url}")
    try:
        list_html = crawler.fetch_html(list_url)
        detail_html = crawler.fetch_html(detail_url)
    except Exception as exc:
        return False, f"페이지를 불러오지 못했습니다: {exc}"

    print("[사이트등록] LLM으로 셀렉터 추론 중...")
    try:
        selectors = llm_agent.infer_site_selectors(list_html, detail_html)
    except llm_agent.LLMError as exc:
        return False, f"셀렉터 추론에 실패했습니다: {exc}"

    print("[사이트등록] 상세 URL 형식 확인 중...")
    template, template_error = _infer_detail_url_template(list_html, detail_url)
    if template_error:
        return False, template_error
    if template:
        print(f"[사이트등록] javascript 링크 게시판 감지 → detail_url_template={template}")

    site = Site(
        site_name=site_name,
        url=list_url,
        list_date_key=selectors["list_date_key"],
        content_body_key=selectors["content_body_key"],
        detail_url_template=template,
    )

    # 시험 크롤링: 목록에서 제목/날짜가 실제로 뽑히는지 확인
    print(f"[사이트등록] 추론된 셀렉터로 목록 시험 크롤링 중... (list_date_key={site.list_date_key})")
    try:
        current = crawler.get_current(site.url, site.list_date_key, site.detail_url_template)
    except Exception as exc:
        return False, (
            f"목록 파싱 시험 실패 (list_date_key=`{site.list_date_key}`): {exc}"
        )

    if not current or not current[0].title.strip() or not current[0].date.strip():
        return False, (
            "목록에서 제목/날짜를 찾지 못했습니다 "
            f"(list_date_key=`{site.list_date_key}`). 셀렉터가 맞는지 직접 확인해주세요."
        )

    first = current[0]

    # 시험 크롤링: 상세 페이지에서 본문(텍스트 또는 이미지)이 실제로 뽑히는지 확인.
    # 관리자가 넣어준 detail_url이 아니라 크롤러가 목록에서 직접 만들어낸 URL로 확인해야
    # 실제 발송 때 쓰이는 경로(= detail_url_template 포함)까지 검증된다.
    if not first.url.lower().startswith("http"):
        first.url = detail_url
    print(f"[사이트등록] 추론된 셀렉터로 본문 시험 크롤링 중... (content_body_key={site.content_body_key})")
    print(f"[사이트등록] 시험 대상 URL: {first.url}")
    try:
        first = crawler.get_content(first, site.content_body_key)
    except Exception as exc:
        return False, (
            f"본문 파싱 시험 실패 (content_body_key=`{site.content_body_key}`): {exc}"
        )

    if not (first.content or "").strip() and not first.images:
        return False, (
            "본문에서 텍스트/이미지를 찾지 못했습니다 "
            f"(content_body_key=`{site.content_body_key}`). 셀렉터가 맞는지 직접 확인해주세요."
        )

    print("[사이트등록] DB/JSON에 저장 중...")
    db_manager.add_site(site)
    db_manager.upsert_site_json(site)
    settings.set_site_list(db_manager.read_all_site_name())
    print(f"[사이트등록] '{site_name}' 등록 완료")

    snippet = (first.content or "").strip()[:300]
    body_desc = snippet if snippet else f"(텍스트 없음, 이미지 {len(first.images)}개)"

    lines = [
        f"**{site_name}** 등록이 완료됐습니다!",
        f"- list_date_key: `{site.list_date_key}`",
        f"- content_body_key: `{site.content_body_key}`",
    ]
    if site.detail_url_template:
        lines.append(f"- detail_url_template: `{site.detail_url_template}`")
    lines += [
        f"- 목록 첫 게시글: {current[0].title} ({current[0].date})",
        f"- 본문 미리보기: {body_desc}",
    ]

    return True, "\n".join(lines)
