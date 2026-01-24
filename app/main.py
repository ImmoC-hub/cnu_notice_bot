import os
from fastapi import FastAPI, Request, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from pypdf import PdfReader
from io import BytesIO

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI


app = FastAPI()
templates = Jinja2Templates(directory="app/templates")

MAX_BYTES = 20 * 1024 * 1024  # 20MB 권장 (원하면 조절)


def extract_text_from_pdf_bytes(pdf_bytes: bytes)c -> str:
    reader = PdfReader(BytesIO(pdf_bytes))
    texts = []
    for page in reader.pages:
        t = page.extract_text() or ""
        if t.strip():
            texts.append(t)
    return "\n\n".join(texts).strip()


async def summarize_bullets(text: str) -> str:
    # Responses API를 쓰도록 설정 (LangChain 문서 참고) :contentReference[oaicite:4]{index=4}
    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        temperature=0.2,
        use_responses_api=True,
    )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1800,
        chunk_overlap=150,
        separators=["\n\n", "\n", " ", ""],
    )
    chunks = splitter.split_text(text)

    if not chunks:
        return "• (추출된 텍스트가 거의 없습니다. 텍스트 기반 PDF인지 확인해 주세요.)"

    # MAP: 각 chunk를 bullet로 요약
    map_prompt = (
        "아래 텍스트를 한국어로 핵심 bullet로 요약해 주세요.\n"
        "- 최대 6개 bullet\n"
        "- 중복 제거\n"
        "- 불필요한 수식/잡담 제거\n\n"
        "텍스트:\n{chunk}"
    )
    partials = []
    for c in chunks[:30]:  # 안전장치: 너무 큰 문서면 chunk 상한 (원하면 조절)
        r = await llm.ainvoke(map_prompt.format(chunk=c))
        partials.append(r.content)

    # REDUCE: partial을 합쳐 최종 bullet로 재요약
    combined = "\n\n".join(partials)
    reduce_prompt = (
        "아래는 문서 일부들의 요약입니다. 전체 문서를 대표하는 최종 요약을 bullet로 만들어 주세요.\n"
        "- 8~12개 bullet\n"
        "- 중요한 수치/날짜/결론 우선\n"
        "- 가능하면 주제별로 묶어서 bullet 순서 구성\n\n"
        f"요약들:\n{combined}"
    )
    final = await llm.ainvoke(reduce_prompt)
    return final.content


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/summarize", response_class=HTMLResponse)
async def summarize(request: Request, pdf: UploadFile = File(...)):
    if pdf.content_type not in ("application/pdf", "application/x-pdf"):
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드해 주세요.")

    data = await pdf.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail=f"파일이 너무 큽니다. (최대 {MAX_BYTES//1024//1024}MB)")

    text = extract_text_from_pdf_bytes(data)

    # '처리 후 삭제' 정책:
    # - 디스크 저장을 안 했고,
    # - data/text는 요청 처리 후 스코프 종료로 해제됩니다.
    summary = await summarize_bullets(text)

    return templates.TemplateResponse(
        "result.html",
        {"request": request, "summary": summary},
    )
