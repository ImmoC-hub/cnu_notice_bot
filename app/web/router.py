from fastapi import APIRouter, Request, Form  # FastAPI primitives
from fastapi.responses import HTMLResponse  # HTML response
from fastapi.templating import Jinja2Templates  # template engine
from app.service import crwal_service  # crawl service
from app.service import summarize_service # summarize_service
from app.config import TEMPLATES_DIR  # template path

router = APIRouter()  # router instance
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))  # template loader


@router.get("/")  # GET home
def show_form(request: Request):  # render form
    return templates.TemplateResponse("index.html", {"request": request})  # render page


@router.post("/crawl", response_class=HTMLResponse)  # POST submit
async def crawl_url(url: str = Form(...), request: Request = ...):  # parse URL
    if not url:  # validate URL
        return templates.TemplateResponse(  # return error page
            "index.html",
            {"request": request, "error": "URL이 비어 있습니다."},
        )
    try:  # parse content
        parsed_html = crwal_service.crawl(url)  # crawl + extract
        return templates.TemplateResponse(  # return result
            "index.html",
            {"request": request, "parsed_html": parsed_html, "url": url},
        )
    except Exception:  # catch fetch/parse error
        return templates.TemplateResponse(  # return error page
            "index.html",
            {"request": request, "error": "페이지를 불러올 수 없습니다. URL을 확인해주세요."},
        )

@router.post("/summary", response_class=HTMLResponse)
async def summary(url:str = Form(...), parsed_html:str = Form(...), request: Request = ...):
    summary = await summarize_service.summarize(parsed_html)
    return templates.TemplateResponse("index.html",
                                      {"request":request, "summary" : summary, "url" : url})
