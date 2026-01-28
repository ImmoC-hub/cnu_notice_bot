from fastapi import APIRouter, Request, HTTPException, Form  # FastAPI
from fastapi.responses import HTMLResponse  # HTML 응답
from fastapi.templating import Jinja2Templates  # 템플릿
from app.service import crawling
from app.config import TEMPLATES_DIR  # 설정

router = APIRouter(prefix="/summary_page")  # 앱 생성
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))  # 템플릿 폴더(절대경로)

@router.get("/") # URL 받는 페이지.
def submit(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.post("/", response_class=HTMLResponse)
async def summarize(url :str = Form(...), request: Request=...):
    if not url:
        raise HTTPException(status_code=412,detail="URL이 비었습니다.")
    try:
        parsed_text = crawling.crawl(url)
        return templates.TemplateResponse("index.html",{"request":request,"text":parsed_text})
    except HTTPException as exc:
        raise HTTPException(status_code=412,detail=exc.detail)
