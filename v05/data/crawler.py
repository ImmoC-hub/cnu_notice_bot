from v05.models import Notice
from v05.config import request_headers

from urllib import urljoin

import requests
from bs4 import BeautifulSoup


def fetch_html(url:str):
    response = requests.get(url,headers=request_headers, timeout=15)
    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text


def parse_list(list_url:str) -> list[Notice]:
    html = fetch_html(list_url)
    frag = BeautifulSoup(html,"lxml")

    table = frag.select_one("table.board-table")

    items: list[Notice]=[]
    for tr in table.select("tbody tr"):
        a = tr.select_one("td.b-td-left a[href]")

        href = a.get("href","")

        url = urljoin(list_url,href.replace("amp;",""))
        title = a.get_text(" ",strip=True)
        date = tr.select_one("b-date").get_text(" ",strip=True)

        items.append(
            Notice(
                url=url,
                title=title,
                date=date,
            )
        )

    return items
        

def parse_content(notice:Notice)->str:
    html = fetch_html(notice.url)
    frag = BeautifulSoup(html,"lxml")

    content = frag.select_one("fr-view").get_text(" ",strip=True)

    notice.content = content
    
    return content