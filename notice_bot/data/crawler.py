import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from models import Notice


def init_crawler(request_headers: str):
    global headers
    headers = request_headers


def fetch_html(url:str):
    response = requests.get(url,headers=headers, timeout = 15)
    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text


def get_current(list_url:str, list_key:str)->list[Notice]:

    html = fetch_html(list_url)
    frag = BeautifulSoup(html,"lxml")

    table = frag.select_one("tbody")
    items=[]
     
    for row in table.select("tr"):

        a = row.select_one("a[href]")
        d = row.select_one(list_key)
        href = a.get("href","")

        if not a : print("제목&URL 파싱 실패!")
        elif not d : print("날짜 파싱 실패!")

        title = a.get_text(" ",strip=True)
        date = d.get_text(" ",strip=True)
        url = urljoin(list_url,href.replace("amp;",""))

        items.append(
            Notice(
                site_url=list_url,
                url=url,
                title=title,
                date=date
            )
        )
    
    if items:
        print("공지 목록을 성공적으로 불러왔습니다.")

    return items


def get_content(content_url:str, content_key:str)->str:
    html = fetch_html(content_url)
    frag = BeautifulSoup(html,"lxml")

    body = frag.select_one(content_key)

    # 1) 불필요 태그 제거
    for t in body.select("script, noscript"):
        t.decompose()

    # 2) 간단한 마크다운 치환(원하시는 규칙대로 조절 가능)
    for t in body.select("b, strong, u"):
        t.replace_with(f"**{t.get_text(' ', strip=True)}**")

    for t in body.select("h1, h2, h3, h4, h5, h6"):
        txt = t.get_text(" ", strip=True)
        t.replace_with(f"\n# {txt}\n")

    for t in body.select("src, table"):
        t.replace_with("\n(현재 버전은 표/이미지를 지원하지 않습니다.)\n")

    if body:
        content = body.get_text(" \n",strip=True)

    return content