from langchain_google_genai import ChatGoogleGenerativeAI
from app.domain.schemas import SummaryPage 
from app.llm_prompts import make_prompts

async def llm_summarize(text:str):

    llm = ChatGoogleGenerativeAI(
        model="gemini-3-flash-preview",
        temperature=0,
    )
    structured_llm = llm.with_structured_output(SummaryPage)

    prompt = make_prompts(text)
    
    result = structured_llm.ainvoke(prompt)

    return await SummaryPage.model_validate(result)