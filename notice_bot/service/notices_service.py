from data import crawler, db_manager
from config import settings
from service import llm_service
from models import Notice


def init_bot():

    db_manager.init_db()
    site_names = db_manager.read_all_site_name()
    if not site_names:
        db_manager.reset_db_site()
        site_names = db_manager.read_all_site_name()
    settings.set_site_list(site_names)


def get_message(site_name: str) -> list[Notice]:

    site = db_manager.read_site(site_name)
    current = crawler.get_current(site.url, site.list_date_key, site.detail_url_template)
    new_notices = db_manager.get_new(site.url, current)

    if not new_notices:
        print("새로운 공지가 없습니다..")

    new_notices.sort(key=lambda x: x.date)

    for i, notice in enumerate(new_notices):

        new_notices[i] = crawler.get_content(notice, site.content_body_key)
        new_notices[i] = llm_service.summarize_notice(new_notices[i])

    return new_notices


def image_ext(data: bytes | bytearray | None) -> str | None:
    """이미지 바이트의 실제 형식을 알아낸다. 모르는 형식이면 None."""
    if not data or not isinstance(data, (bytes, bytearray)):
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    return None
