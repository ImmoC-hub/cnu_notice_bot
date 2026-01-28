from app.infra import fetcher, parser
from app.domain.schemas import Summary_page 

def crawl(url : str)->str:
    html = fetcher.fetch_html(url)
    text = parser.extract_text(html,url)
    return text