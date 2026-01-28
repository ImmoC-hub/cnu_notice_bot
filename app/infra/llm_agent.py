from langchain_google_genai import ChatGoogleGenerativeAI
import llm_prompts

llm = ChatGoogleGenerativeAI(
    model="gemini-3-flash-preview",
    temperature=0,
)

res = llm.invoke(llm_prompts.MESSAGES)

