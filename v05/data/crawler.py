from v05.models import Notice
from v05.config import settings_com

from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


def fetch_html(url:str):
    response = requests.get(url,headers=settings_com.request_headers, timeout=15)
    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text


def parse_list(list_url:str) -> list[Notice]:
    html = fetch_html(list_url)
    frag = BeautifulSoup(html,"lxml")

    table = frag.select_one("tbody")

    items: list[Notice]=[]
    for tr in table.select("tr"):

        a = tr.select_one("a[href]")
        d = tr.select_one(".b-date")
        href = a.get("href","")

        url = urljoin(list_url,href.replace("amp;",""))
        title = a.get_text(" ",strip=True)
        date = d.get_text(" ",strip=True)
        

        items.append(
            Notice(
                url=url,
                title=title,
                date=date,
            )
        )

    if items:
        print("공지 크롤링 성공!")

    return items
        

def parse_content(url:str)->str:
    html = fetch_html(url)
    frag = BeautifulSoup(html,"lxml")

    body = frag.select_one(".fr-view")
    content = body.get_text(" \n",strip=True)
    
    return content