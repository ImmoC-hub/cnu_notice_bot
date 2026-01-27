#crolling_service
...

#summary_service.py
from langchain_openai import ChatOpenAI  # LLM
from langchain_core.messages import SystemMessage, HumanMessage  # 메시지
from app.schemas import SummaryDoc  # 스키마
from app.config import OPENAI_MODEL  # 설정

SYS_PROMPT = (
    "당신은 한국어 문서 요약기입니다. 반드시 지정된 JSON 스키마로만 답하세요.\n"
    "- sections: 큰 주제 3~7개\n"
    "- bullets: 핵심만. level=0은 메인, level=1은 보조(필요하면 2~3도 가능)\n"
    "- 불릿 text는 한 문장 중심으로 간결하게\n"
    "- 중복 내용 최소화\n"
)

async def summarize_structured(text: str) -> SummaryDoc: #  ainvoke 사용을 위해 async 사용.
    llm = ChatOpenAI(model=OPENAI_MODEL, temperature=0)  # temperature = 0 -> 결정적 출력
    structured_llm = llm.with_structured_output(SummaryDoc)  # 스키마 강제

    messages = [
        SystemMessage(content=SYS_PROMPT),
        HumanMessage(content=f"다음 내용을 구조화 요약하세요:\n{text}"),
    ]

    result = await structured_llm.ainvoke(messages)  # 비동기 호출(동기는 invoke)
    return SummaryDoc.model_validate(result)  # dict면 검증 후 변환


# ui_service.py
from app.schemas import SummaryDoc  # 입력 타입

def build_nested_for_ui(doc: SummaryDoc) -> list[dict]:
    out: list[dict] = []  # 최종 UI 데이터
    for sec in doc.sections:  # 섹션 순회
        bullets: list[dict] = []  # 최상위 불릿들
        current: dict | None = None  # 하위가 붙을 대상
        for b in sec.bullets:  # 불릿 순회
            if b.level == 0:  # 최상위
                current = {"text": b.text, "sub": []}  # 새 항목
                bullets.append(current)  # 추가
            else:  # 하위
                if current is None:  # 최상위 없이 하위가 나오면
                    current = {"text": "(요약)", "sub": []}
                    bullets.append(current)
                current["sub"].append(b.text)  # 하위 추가
        out.append({"title": sec.title, "bullets": bullets})  # 각 섹션에 대해 [{"title", ["level0","level1~3"]] 형태로 저장.
    return out
