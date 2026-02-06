import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    discord_token: str
    db_path: str
    guild_id: int | None
    list_url: str


def load_settings() -> Settings:
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN이 설정되어 있지 않습니다. .env를 확인하세요.")

    db_path = os.getenv("DB_PATH", "").strip()

    guild_id_raw = os.getenv("DISCORD_GUILD_ID", "").strip()
    guild_id = int(guild_id_raw) if guild_id_raw else None

    # 요구사항 고정 URL
    list_url = "https://computer.cnu.ac.kr/computer/notice/bachelor.do"

    return Settings(
        discord_token=token,
        db_path=db_path,
        guild_id=guild_id,
        list_url=list_url,
    )
