from fastapi import FastAPI, Request, UploadFile, File, HTTPException  # FastAPI
from fastapi.responses import HTMLResponse  # HTML 응답
from fastapi.templating import Jinja2Templates  # 템플릿

from app.config import TEMPLATES_DIR, MAX_BYTES, MAX_CHARS  # 설정
from app.services.pdf_service import extract_text_from_pdf_bytes, clip_text  # PDF 처리
from app.services.summary_service import summarize_structured  # LLM 요약
from app.services.ui_service import build_nested_for_ui  # UI 변환

app = FastAPI()  # 앱 생성
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))  # 템플릿 폴더(절대경로)

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/summarize", response_class=HTMLResponse)
async def summarize(request: Request, pdf: UploadFile = File(...)):
    if pdf.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드할 수 있어요.")

    data = await pdf.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="파일이 너무 커요. (20MB 이하)")

    full_text = extract_text_from_pdf_bytes(data)
    if not full_text.strip():
        raise HTTPException(status_code=400, detail="PDF에서 텍스트를 추출하지 못했어요.")

    clipped_text, truncated = clip_text(full_text, MAX_CHARS)
    if truncated:
        raise HTTPException(status_code=413, detail="글자가 너무 많아요.")
    doc = await summarize_structured(clipped_text)
    summary_ui = build_nested_for_ui(doc)

    return templates.TemplateResponse(
        "result.html",  # 현재 파일명이 result.html 이므로 유지
        {
            "request": request,
            "summary_ui": summary_ui,
            "char_count": len(full_text),
            "used_chars": len(clipped_text),
        },
    )
