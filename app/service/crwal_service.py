from app.infra import fetcher, parser  # infra dependencies


def crawl(url: str) -> str:  # fetch and parse content
    html = fetcher.fetch_html(url)  # download HTML
    content_html = parser.extract_html(html, url)  # extract main HTML
    return content_html  # return HTML string
