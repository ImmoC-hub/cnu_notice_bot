

from data import crawler, db_manager
from models import Site, Setting

def init_bot(setting:Setting):

    db_manager.init_db(setting.db_path)
    crawler.init_crawler(setting.request_headers)
    

def message(site:Site)->list[str]:

    print("messenger를 시작합니다...")
    current = crawler.get_current(site.url,site.list_key)
    print("공지 목록 크롤링 성공!")
    new_notices = db_manager.get_new(site.url, current)
    if new_notices:
        print("새로운 공지가 있습니다!")
    else:
        print("새로운 공지가 없습니다..")
    new_notices.sort(key=lambda x: x.date)

    messages = []

    print("새로운 공지의 본문을 불러옵니다...")
    for new_one in new_notices:

        msg = (
                f"**제목** : {new_one.title}\n"
                f"**등록일** : {new_one.date}\n"
                f"**URL** : {new_one.url}\n\n"
        )    
        content = crawler.get_content(new_one.url, site.content_key)
        if len(content) > 1800:
            print("공지 본문이 너무 깁니다.")
            msg += "내용이 너무 깁니다. URL을 눌러 본문을 확인해주세요."
        else:
            msg+=content
        
        messages.append(msg)

    return messages

    

