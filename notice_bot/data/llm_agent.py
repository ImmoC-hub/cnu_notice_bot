from __future__ import annotations

import json as json_lib
import re

import requests
from bs4 import BeautifulSoup

from config import settings


class LLMError(Exception):
    pass


SYSTEM_PROMPT = "너는 대학교 공지사항을 간결하게 요약해주는 비서야."


def _build_prompt(title: str, content: str) -> str:
    return (
        "다음은 대학교 공지사항 본문이야. 핵심 내용을 한국어로 3~5문장 이내로 "
        "간결하게 요약해줘. 날짜, 장소, 대상, 신청 방법, 마감 기한처럼 중요한 정보는 "
        "빠뜨리지 말고, 인사말이나 서식 같은 불필요한 내용은 제거해줘. "
        "요약 결과만 출력하고 다른 말은 덧붙이지 마.\n\n"
        f"[제목]\n{title}\n\n[본문]\n{content}"
    )


def summarize(title: str, content: str) -> str:
    print(f"[LLM] 요약 요청 준비 중... (제목: {title[:40]})")

    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_prompt(title, content)},
        ],
        "stream": False,
    }

    print(f"[LLM] Ollama에 요약 요청 전송 중... (model={settings.ollama_model})")
    try:
        response = requests.post(
            f"{settings.ollama_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=settings.ollama_timeout,
        )
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        raise LLMError(f"로컬 LLM 요청 실패: {exc}") from exc

    print("[LLM] 응답 수신, 파싱 중...")
    summary = (data.get("message") or {}).get("content", "").strip()
    if not summary:
        raise LLMError("로컬 LLM 응답이 비어있습니다.")

    print(f"[LLM] 요약 완료 ({len(summary)}자)")
    return summary


SELECTOR_SYSTEM_PROMPT = (
    "너는 HTML 구조를 분석해서 BeautifulSoup의 CSS select()에 바로 쓸 수 있는 "
    "CSS 셀렉터를 찾아주는 도우미야. 반드시 아래에 명시된 두 개의 키만 가진 JSON "
    "객체 하나만 출력해. 그 외의 키, 설명, 코드블록은 절대 출력하지 마. 주어진 HTML이 "
    "로그인 페이지이거나 공지/게시글 목록·본문이 아니라고 판단되면 두 값을 모두 "
    "null로 출력해."
)


def _strip_noise(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.select("script, style, noscript"):
        tag.decompose()
    return str(soup)


def _looks_like_login_page(html: str) -> bool:
    soup = BeautifulSoup(html, "lxml")
    return soup.select_one("input[type='password']") is not None


def _build_selector_prompt(list_html: str, detail_html: str) -> str:
    return (
        "아래는 대학교 게시판의 [목록 페이지]와, 그 목록의 게시글 하나를 열었을 때 나오는 "
        "[상세 페이지] HTML 전체야.\n\n"
        "다음 두 가지 CSS 셀렉터를 찾아서 JSON으로만 응답해줘.\n"
        "1. list_date_key: [목록 페이지]에서 게시글 한 줄(<tr>) 안에 있는, "
        "등록일/작성일 텍스트를 담은 요소의 CSS 셀렉터 (예: \".b-date\", \"td.date\")\n"
        "2. content_body_key: [상세 페이지]에서 게시글 본문(제목·첨부파일 영역 제외, "
        "실제 내용)을 감싸는 컨테이너 요소의 CSS 셀렉터 (예: \".fr-view\", \".board_viewDetail\")\n\n"
        "출력 형식(이 JSON 객체 하나만, 다른 텍스트/키 없이):\n"
        "{\"list_date_key\": \"...\", \"content_body_key\": \"...\"}\n\n"
        f"[목록 페이지 HTML]\n{list_html}\n\n[상세 페이지 HTML]\n{detail_html}"
    )


def infer_site_selectors(list_html: str, detail_html: str) -> dict[str, str]:
    print("[LLM] 로그인 페이지 여부 확인 중...")
    if _looks_like_login_page(list_html) or _looks_like_login_page(detail_html):
        raise LLMError(
            "목록 또는 상세 페이지가 로그인 페이지로 보입니다. "
            "로그인 없이 접근 가능한 공지 게시판 URL을 입력해주세요."
        )

    print("[LLM] HTML 정제 중 (script/style 제거)...")
    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": SELECTOR_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": _build_selector_prompt(
                    _strip_noise(list_html), _strip_noise(detail_html)
                ),
            },
        ],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1},
    }

    print(f"[LLM] Ollama에 셀렉터 추론 요청 전송 중... (model={settings.ollama_model})")
    try:
        response = requests.post(
            f"{settings.ollama_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=settings.ollama_registration_timeout,
        )
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        raise LLMError(f"로컬 LLM 셀렉터 추론 요청 실패: {exc}") from exc

    print("[LLM] 응답 파싱 중...")
    raw = (data.get("message") or {}).get("content", "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()

    try:
        parsed = json_lib.loads(raw)
    except Exception as exc:
        raise LLMError(f"로컬 LLM 응답 JSON 파싱 실패: {exc} / raw={raw[:200]}") from exc

    list_date_key = str(parsed.get("list_date_key") or "").strip()
    content_body_key = str(parsed.get("content_body_key") or "").strip()

    if not list_date_key or not content_body_key:
        raise LLMError(f"로컬 LLM이 셀렉터를 찾지 못했습니다: {str(parsed)[:200]}")

    print(f"[LLM] 셀렉터 추론 완료: list_date_key={list_date_key}, content_body_key={content_body_key}")
    return {"list_date_key": list_date_key, "content_body_key": content_body_key}
