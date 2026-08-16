import os
from models import Setting
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()



settings = Setting(
    discord_bot_token=os.getenv("DISCORD_BOT_TOKEN","").strip(),
    db_path=os.getenv("DB_PATH","").strip(),
    json_path=str(Path(os.getenv("JSON_PATH","").strip()).expanduser().resolve()),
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
    base_site=["컴인_학사공지","컴인_교내일반소식","컴인_사업단소식"],
    client_secret_path=str(
    Path("notice_bot/client_secret.json")
    .expanduser()
    .resolve()
    ),
    web_url="http://localhost:8000",
    google_scopes=["https://www.googleapis.com/auth/calendar.events"],
    ollama_url=os.getenv("OLLAMA_URL", "http://localhost:11434").strip(),
    ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b").strip(),
    ollama_timeout=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60").strip()),
    ollama_registration_timeout=int(os.getenv("OLLAMA_REGISTRATION_TIMEOUT_SECONDS", "180").strip())

    # google_client_id=os.getenv("GOOGLE_CLIENT_ID"),
    # google_project_id=os.getenv("GOOGLE_PROJECT_ID"),
    # google_auth_uri=os.getenv("AUTH_URI"),
    # google_token_uri=os.getenv("GOOGLE_TOKEN_URI"),
    # google_auth_provider_x509_cert_url=os.getenv("AUTH_PROVIDER_X509_CERT_URL")
)