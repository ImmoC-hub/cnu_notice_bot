from v05.models import Notice, ImportantNotice
from v05.data.db_manager import make_scrapped, dismiss_scrapped, is_scrapped

def is_scrap(notice:Notice|ImportantNotice)->bool:
    return is_scrapped(notice)

def make_scrap(notice:Notice,content:str):
    make_scrapped(notice,content)
    print("스크랩했습니다.")

def dismiss_scrap(notice:ImportantNotice):
    dismiss_scrapped(notice.url)
    print("스크랩 해제되엇습니다.")

