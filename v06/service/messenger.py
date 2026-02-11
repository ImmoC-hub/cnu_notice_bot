

from data import crawler, db_manager
from models import Site, Setting

def init_bot(setting:Setting):

    db_manager.init_db(setting.db_path)
    crawler.init_crawler(setting.request_headers)
    

def message(site:Site)->list[str]:

    current = crawler.get_current(site.url,site.list_key)
    new_notices = db_manager.get_new(site.site, current)
    new_notices.sort(key=lambda x: x.date,reverse=True)

    messages = []

    for new_one in new_notices:

        msg = (
                f"**제목** : {new_one.title}\n"
                f"**등록일** : {new_one.date}\n"
                f"**URL** : {new_one.url}\n\n"
        )    
        msg += crawler.parse_content(new_one.url,site.content_key)
    
        messages.append(msg)

    return messages

    

