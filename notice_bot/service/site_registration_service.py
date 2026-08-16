from __future__ import annotations

from data import crawler, db_manager, llm_agent
from models import Site
from config import settings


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

    site = Site(
        site_name=site_name,
        url=list_url,
        list_date_key=selectors["list_date_key"],
        content_body_key=selectors["content_body_key"],
    )

    # 시험 크롤링: 목록에서 제목/날짜가 실제로 뽑히는지 확인
    print(f"[사이트등록] 추론된 셀렉터로 목록 시험 크롤링 중... (list_date_key={site.list_date_key})")
    try:
        current = crawler.get_current(site.url, site.list_date_key)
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

    # 시험 크롤링: 상세 페이지에서 본문(텍스트 또는 이미지)이 실제로 뽑히는지 확인
    print(f"[사이트등록] 추론된 셀렉터로 본문 시험 크롤링 중... (content_body_key={site.content_body_key})")
    first.url = detail_url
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

    return True, (
        f"**{site_name}** 등록이 완료됐습니다!\n"
        f"- list_date_key: `{site.list_date_key}`\n"
        f"- content_body_key: `{site.content_body_key}`\n"
        f"- 목록 첫 게시글: {current[0].title} ({current[0].date})\n"
        f"- 본문 미리보기: {body_desc}"
    )
