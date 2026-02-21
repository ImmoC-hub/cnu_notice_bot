

from data import crawler, db_manager
from models import Site, Setting
from config import settings

def init_bot(setting:Setting):

    db_manager.init_db(setting.db_path)
    crawler.init_crawler(setting.request_headers)
    settings.set_site_list(db_manager.read_all_site_name())
    

def get_message(site_name:str)->list[str]:

    site = db_manager.read_site(site_name)
    current = crawler.get_current(site.url,site.list_key)
    new_notices = db_manager.get_new(site.url, current)

    if not new_notices:
        print("새로운 공지가 없습니다..")

    new_notices.sort(key=lambda x: x.date)

    messages = []

    for new_one in new_notices:
            
        content = crawler.get_content(new_one.url, site.content_key)
        if len(content) > 1800:
            content="본문이 너무 깁니다. URL을 눌러 확인해주세요."

        msg = (
                f"**제목** : {new_one.title}\n"
                f"**등록일** : {new_one.date}\n"
                f"**URL** : {new_one.url}\n\n"
                f"\n{content}"
        )
        
        messages.append(msg)

    return messages

    

