from v05.data.crawler import parse_content
from v05.models import ImportantNotice

def read_content(url:str)->[str,str]:
    return url,parse_content(url)

