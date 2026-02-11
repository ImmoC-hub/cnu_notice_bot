

from data import crawler, db_manager
from models import Site, Setting

def init_bot(setting:Setting):

    global headers
    headers = setting.request_headers

    db_manager.init_db(setting.db_path)
    

def message(site:Site)->list[str]:

    current = crawler.get_current(site, headers)
    new_notices = db_manager.get_new(site, current)
    new_notices.sort(key=lambda x: x.date,reverse=True)

    messages = []

    for new_one in new_notices:

        messages.append(
            (
                f"**제목** : {new_one.title}\n"
                f"**등록일** : {new_one.date}\n"
                f"**URL** : {new_one.url}\n\n"
            )
            + new_one.content
        ) 

    return messages

    

