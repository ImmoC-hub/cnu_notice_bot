

from data import crawler, db_manager
from config import settings
import io
import discord
from models import Notice

def init_bot():

    db_manager.init_db()
    site_names=db_manager.read_all_site_name()
    if not site_names: 
        db_manager.reset_db_site()
        site_names=db_manager.read_all_site_name()
    settings.set_site_list(site_names)
    

def get_message(site_name:str)->list[Notice]:

    site = db_manager.read_site(site_name)
    current = crawler.get_current(site.url,site.list_date_key)
    new_notices = db_manager.get_new(site.url, current)

    if not new_notices:
        print("새로운 공지가 없습니다..")

    new_notices.sort(key=lambda x: x.date)

    for i, notice in enumerate(new_notices):
<<<<<<< HEAD

        content = crawler.get_content(notice, site.content_body_key)
        summary,  = content
        new_notices[i] = summary

=======
        new_notices[i] = crawler.get_content(notice, site.content_body_key)
>>>>>>> 5fb170ab83775d341e9bdd5966f24ae5811d8562

    return new_notices


from typing import Iterable, Union

BytesLike = Union[bytes, bytearray]

def byte_to_image(data: Union[BytesLike, Iterable[BytesLike], None]) -> list[discord.File]:
    if data is None:
        print("data is None")
        return []

    # ✅ bytes/bytearray 하나만 들어온 경우 -> 리스트로 감싸기
    if isinstance(data, (bytes, bytearray)):
        data_iter = [data]
    else:
        data_iter = data

    imgs: list[discord.File] = []
    for d in data_iter:
        if d is None:
            continue
        if not isinstance(d, (bytes, bytearray)):
            print(f"[byte_to_image] bytes가 아닌 값이 들어왔습니다: {type(d)} / value={repr(d)[:80]}")
            continue

        ext = _detect_image_ext(d)
        fp = io.BytesIO(d)
        imgs.append(discord.File(fp=fp, filename=f"image{len(imgs)}.{ext}"))

    return imgs


def _detect_image_ext(data: bytes | bytearray) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    raise ValueError("지원하지 않는 이미지 형식입니다(PNG/JPG/GIF/WEBP만).")
