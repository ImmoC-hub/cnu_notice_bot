from app.infra.llm_agent import llm_summarize
from app.infra.parser import extract_text

async def summarize(parsed_html : str) -> dict :
    parsed_text = extract_text(parsed_html)
    summary = await llm_summarize(parsed_text)

    return summary
