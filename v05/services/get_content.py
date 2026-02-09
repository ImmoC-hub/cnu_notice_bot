from v05.data.crawler import parse_content
from v05.models import ImportantNotice

def get_content(url:str)->tuple[str,str]:
    return (url,parse_content(url))

