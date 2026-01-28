from langchain_core.messages import SystemMessage, HumanMessage

SM = ["당신은 한국어 구조화 에이전트 입니다.",
      "반드시 JSON 문서 형태로 응답하세요.",
      ]

HM = ["다음을 구조화 하세요."]


def make_prompts(text: str)->tuple[SystemMessage,HumanMessage]:
    MESSAGES = (
    SystemMessage(content=SM),
    HumanMessage(content=(HM+"\n"+text))
    )
    return MESSAGES