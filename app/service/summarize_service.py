from app.domain.schemas import SummaryPage
from app.infra.llm_agent import llm_summarize

async def summarize(text : str, url : str) -> dict :
    
    summary = await llm_summarize(text)
    summary.url = url
    
    out = summary.model_dump_json()

    return out
