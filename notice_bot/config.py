import os
from models import Setting, Site
from dotenv import load_dotenv

load_dotenv()

settings = Setting(
    discord_bot_token=os.getenv("DISCORD_BOT_TOKEN","").strip(),
    db_path=os.getenv("DB_PATH","").strip(),
    json_path=os.getenv("JSON_PATH","").strip(),
    test_guild_id=int(os.getenv("TEST_GUILD_ID","").strip()),
    test_channel_id=int(os.getenv("TEST_CHANNEL_ID","").strip()),
    request_headers={  # request headers
        "User-Agent": (  # browser-like UA
             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",  # preferred language
    },
    base_site=["컴인_학사공지","컴인_교내일반소식","컴인_사업단소식"]
)