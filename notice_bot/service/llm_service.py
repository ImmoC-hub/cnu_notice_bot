from __future__ import annotations

from data import llm_agent
from models import Notice


def summarize_notice(notice: Notice) -> Notice:
    print(f"[LLM] '{notice.title}' 요약 대상 여부 판단 중...")
    content = (notice.content or "").strip()

    # 본문 텍스트 없이 이미지(파일)만 있는 공지는 요약 없이 그대로 보낸다.
    if not content:
        print(f"[LLM] '{notice.title}' 본문 텍스트 없음(이미지만 존재) → 요약 생략")
        return notice

    print(f"[LLM] '{notice.title}' 요약 시작")
    try:
        notice.content = llm_agent.summarize(notice.title, content)
        print(f"[LLM] '{notice.title}' 요약 완료")
    except llm_agent.LLMError as exc:
        print(f"[LLM] '{notice.title}' 요약 실패, 원문으로 대체합니다: {exc}")

    return notice
