import os
from models import Setting, Site
from dotenv import load_dotenv


load_dotenv()


settings = Setting(
    discord_bot_token=os.getenv("DISCORD_BOT_TOKEN","").strip(),
    db_path=os.getenv("DB_PATH","").strip(),
    guild_id=os.getenv("DISCORD_GUILD_ID","").strip(),
    request_headers={  # request headers
        "User-Agent": (  # browser-like UA
             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",  # preferred language
    }
)

sites = [
    Site(
        site="COM_bachelor",
        url=os.getenv("COM_BACHELOR_NOTICE"),
        list_key=".b-date",
        content_key=".fr-view",
        channel_id=int(os.getenv("COM_CHANNEL_ID"))
    ),
    Site(
        site="COM_normal",
        url=os.getenv("COM_NORMAL_NOTICE"),
        list_key=".b-date",
        content_key=".fr-view",
        channel_id=int(os.getenv("COM_CHANNEL_ID"))
    ),
    Site(
        site="SWUV",
        url=os.getenv("SWUV"),
        list_key=".b-date",
        content_key=".fr-view",
        channel_id=int(os.getenv("SWUV_CHANNEL_ID"))
    ),
    Site(
        site="CNU_normal",
        url=os.getenv("CNU_NORMAL"),
        list_key=".date ",
        content_key=".board_viewDetail",
        channel_id=int(os.getenv("CNU_CHANNEL_ID"))
    ),
    Site(
        site="CNU_entp",
        url=os.getenv("CNU_ENTERPRISE"),
        list_key=".date ",
        content_key=".board_viewDetail",
        channel_id=int(os.getenv("CNU_CHANNEL_ID"))
    ),
    Site(
        site="CNU_edu",
        url=os.getenv("CNU_EDUCATION"),
        list_key=".date ",
        content_key=".board_viewDetail",
        channel_id=int(os.getenv("CNU_CHANNEL_ID"))
    ),
    Site(
        site="DORM_imp",
        url=os.getenv("DORM_IMPORTANT"),
        list_key=".date",
        content_key=".board_viewDetail",
        channel_id=int(os.getenv("DORM_CHANNEL_ID"))
    ),
    Site(
        site="DORM_normal",
        url=os.getenv("DORM_NORMAL"),
        list_key=".date",
        content_key=".board_viewDetail",
        channel_id=int(os.getenv("DORM_CHANNEL_ID"))
    ),
]