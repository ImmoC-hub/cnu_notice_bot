

from data import crawler, db_manager
from config import settings
import io
import discord

def init_bot():

    db_manager.init_db()
    settings.set_site_list(db_manager.read_all_site_name())
    site_names=db_manager.read_all_site_name()
    if not site_names: db_manager.reset_db_site()
    

def get_message(site_name:str)->list[tuple[str,list[bytes]|None]]:

    site = db_manager.read_site(site_name)
    current = crawler.get_current(site.url,site.list_key)
    new_notices = db_manager.get_new(site.url, current)

    if not new_notices:
        print("새로운 공지가 없습니다..")

    new_notices.sort(key=lambda x: x.date)

    messages = []

    for notice in new_notices:
            
        notice = crawler.get_content(notice, site.content_key)

        messages.append(notice.to_message())

    return messages


def byte_to_image(data:list[bytes]|None):
    if data==None: return None

    imgs=[]
    for d in data:
        ext = _detect_image_ext_and_mime(d)
        fp = io.BytesIO(d)
        file = discord.File(fp=fp, filename=f"image{len(imgs)}.{ext}")
        imgs.append(file)

    if len(imgs)==1:
        return imgs[0]
    else:
        return imgs

def _detect_image_ext_and_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):  # JPEG SOI
        return "jpg"
    raise ValueError("PNG/JPEG 바이트가 아닙니다.")
