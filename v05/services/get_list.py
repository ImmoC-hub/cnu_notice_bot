from v05.data.crawler import parse_list
from v05.data.db_manager import renew_table, get_list, get_allscrap
from v05.models import Notice, ImportantNotice

def get_notice()->list[Notice]:
    print("저장된 공지 목록을 불러옵니다...")
    saved_notices = get_list()
    if saved_notices :
        print("공지를 성공적으로 불러왔습니다.")
        return saved_notices
    else:
        print("공지를 불러오지 못했습니다.")
        return []


def get_new(url:str)->list[Notice]:
    print("새로운 공지를 불러옵니다...")
    current_page1 = parse_list(url)
    print(f"현재 공지 {len(current_page1)} 개")
    new_notices = renew_table(current_page1)
    return new_notices

def get_scrap()->list[ImportantNotice]:
    print("스크랩한 공지를 불러옵니다...")
    return get_allscrap()
    
