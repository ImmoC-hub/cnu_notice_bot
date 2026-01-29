from langchain_core.messages import SystemMessage, HumanMessage

SM = (
    "당신은 한국어 문서 요약기입니다. 출력은 반드시 '유효한 JSON'이어야 하며, JSON 이외의 텍스트/마크다운/코드블록을 절대 포함하지 마세요.\n"
    "다음 스키마를 따르세요(추가 키 금지):\n"
    "{\n"
    '  "title": string,\n'
    '  "date": string,\n'
    '  "description": string,\n'
    '  "deadline"?: string\n'
    "}\n"
    "- title/date/description은 가능한 한 문서에서 근거를 찾고, 근거가 없으면 빈 문자열(\"\"\")로 두세요(추정 금지).\n"
    "- deadline은 문서에 '명시된 마감'이 있을 때만 포함하고, 없으면 키를 생략하세요.\n"
    "- date 형식: YYYY.MM.DD (예: 2026.01.01)\n"
    "- deadline 형식: YYYY.MM.DD HH시 (예: 2026.02.01 19시)\n"
    "- description은 핵심만 1~4문장으로, 중복 최소화.\n"
)

HM = "다음 문서를 위 스키마 JSON으로 구조화하세요:\n\n"

def make_prompts(text: str)->tuple[SystemMessage,HumanMessage]:
    MESSAGES = (
    SystemMessage(content=SM),
    HumanMessage(content=(HM+text))
    )
    return MESSAGES