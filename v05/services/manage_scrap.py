from v05.models import Notice, ImportantNotice
from v05.data.db_manager import make_scrap, dismiss_scrap, is_scrap

def is_scrap(notice:Notice|ImportantNotice)->bool:
    is_scrap(notice)

def make_scrap(notice:Notice,content:str):
    make_scrap(notice,content)

def dismiss_scrap(notice:ImportantNotice):
    dismiss_scrap(notice)

