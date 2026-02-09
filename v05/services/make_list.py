from v05.data.crawler import parse_list
from v05.data.db_manager import renew_table, get_list, get_allscrap

def make_notice()->list[str]:
    print("저장된 공지 목록을 불러옵니다...")
    return get_list()


def make_new(url:str)->list[str]:
    print("새로운 공지를 불러옵니다...")
    current_page1 = parse_list(url)
    new_notices = renew_table(current_page1)
    return new_notices

def make_scrap()->list[str]:
    print("스크랩한 공지를 불러옵니다...")
    return get_allscrap()
    
