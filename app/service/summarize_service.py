from app.infra.llm_agent import llm_summarize

async def summarize(text : str) -> dict :
    
    summary = await llm_summarize(text)

    return summary
