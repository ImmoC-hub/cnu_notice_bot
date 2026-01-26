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

async def summarize_structured(text: str) -> SummaryDoc:
    llm = ChatOpenAI(model=OPENAI_MODEL, temperature=0)  # 결정적 출력
    structured_llm = llm.with_structured_output(SummaryDoc)  # 스키마 강제

    messages = [
        SystemMessage(content=SYS_PROMPT),
        HumanMessage(content=f"다음 내용을 구조화 요약하세요:\n\n{text}"),
    ]

    result = await structured_llm.ainvoke(messages)  # 비동기 호출
    if isinstance(result, SummaryDoc):  # 이미 객체면
        return result
    return SummaryDoc.model_validate(result)  # dict면 검증 후 변환
