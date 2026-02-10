import os
from dataclasses import dataclass
from dotenv import load_dotenv





load_dotenv()

@dataclass(frozen=True)
class Settings:
    title : str
    discord_token: str
    db_path: str
    base_url: str
    request_headers : str
    channel_id : str
    guild_id : int




def load_settings(title:str) -> Settings:
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN이 설정되어 있지 않습니다. .env를 확인하세요.")

    db_path = os.getenv("DB_PATH", "").strip()

    base_url = os.getenv(title,"").strip()

    channel_id = os.getenv("DISCORD_CHANNEL_ID","").strip()

    guild_id = int(os.getenv("DISCORD_GUILD_ID", "").strip())

    request_headers = {  # request headers
        "User-Agent": (  # browser-like UA
             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",  # preferred language
    }

    return Settings(
        title=title,
        discord_token=token,
        db_path=db_path,
        base_url=base_url,
        request_headers = request_headers,
        channel_id=channel_id,
        guild_id=guild_id
    )


settings_com = load_settings("CNU_COMPUTER_NOTICE")