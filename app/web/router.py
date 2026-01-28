from fastapi import APIRouter, Request, HTTPException  # FastAPI
from fastapi.responses import HTMLResponse  # HTML 응답
from fastapi.templating import Jinja2Templates  # 템플릿
from app.service import crawler
from app.config import TEMPLATES_DIR  # 설정

router = APIRouter(prefix="summary_page")  # 앱 생성
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))  # 템플릿 폴더(절대경로)

@router.get("")
@router.get("/") # URL 받는 페이지.
def submit(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.post("", response_class=HTMLResponse)
@router.post("/", response_class=HTMLResponse)
async def summarize(url : str|None, request: Request):
    if not url:
        raise HTTPException(status=412,detail="URL이 비었습니다.")
    try:
        parsed_text = crawler.crawl(url)
        return templates.TemplateResponse("index.html",{"request":request,"text":parsed_text})
    except HTTPException as exc:
        raise HTTPException(status=412,detail=exc.msg)
