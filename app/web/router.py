from fastapi import APIRouter, Request, HTTPException, Form  # FastAPI
from fastapi.responses import HTMLResponse  # HTML 응답
from fastapi.templating import Jinja2Templates  # 템플릿
from app.service import crwaler_service
from app.config import TEMPLATES_DIR  # 설정

router = APIRouter()  # 앱 생성
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))  # 템플릿 폴더(절대경로)

@router.get("/") # URL 받는 페이지.
def show_form(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.post("/", response_class=HTMLResponse)
async def parse_url(url :str = Form(...), request: Request=...):
    if not url:
        raise templates.TemplateResponse("index.html",{"request":request,"error":"URL이 비었습니다."})
    try:
        parsed_text = crwaler_service.crawl(url)
        return templates.TemplateResponse("index.html",{"request":request,"parsed_text":parsed_text})
    except Exception:
        raise templates.TemplateResponse("index.html",{"request":request,"error":"페이지를 불러올 수 없습니다. URL을 확인해 주세요."})
