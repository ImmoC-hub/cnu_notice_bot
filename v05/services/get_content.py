from v05.data.crawler import parse_content
from v05.models import ImportantNotice

def get_content(url:str)->str:
    return parse_content(url)

