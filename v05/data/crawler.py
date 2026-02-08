from v05.models import Notice, ImportantNotice

from v05.config import request_headers

import requests
from bs4 import BeautifulSoup


def fetch_html(url:str):
    response = requests.get(url,headers=request_headers, timeout=15)
    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text