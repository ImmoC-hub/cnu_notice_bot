import os
from pathlib import Path

from models import Setting
from dotenv import load_dotenv

# 프로젝트 루트 (notice_bot/config.py 에서 한 단계 위)
_ROOT = Path(__file__).resolve().parent.parent

# 실행 위치(systemd의 WorkingDirectory 등)에 휘둘리지 않게 .env 위치를 못박는다.
load_dotenv(Path(__file__).resolve().parent / ".env")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "y", "yes", "on")


def _env_ids(name: str) -> list[str]:
    """쉼표로 구분된 슬랙 ID 목록을 읽는다. (U01ABC 처럼 문자열이다)"""
    raw = os.getenv(name, "").strip()
    ids = []
    for chunk in raw.replace(" ", "").split(","):
        if chunk:
            ids.append(chunk)
    return ids


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        print(f"[config] {name}이(가) 숫자가 아니어서 기본값 {default}을(를) 씁니다: {raw}")
        return default


def _env_path(name: str, default: str) -> str:
    """경로 설정을 OS에 상관없이 읽는다.

    윈도우에서 쓰던 백슬래시 경로(notice_bot\\sites_info.json)가 리눅스(라즈베리파이)에서
    파일명 통째로 잡히지 않도록 구분자를 정규화하고, 상대 경로는 실행 위치가 아니라
    프로젝트 루트를 기준으로 해석한다.
    """
    raw = (os.getenv(name, "") or "").strip().replace("\\", "/")
    path = Path(raw) if raw else Path(default)
    path = path.expanduser()
    if not path.is_absolute():
        path = _ROOT / path
    return str(path)


settings = Setting(
    slack_bot_token=os.getenv("SLACK_BOT_TOKEN", "").strip(),
    slack_app_token=os.getenv("SLACK_APP_TOKEN", "").strip(),
    # 슬랙 앱 설정에 등록한 슬래시 명령 이름. 한글 명령이 막히는 경우가 있어
    # 코드에 박지 않고 .env에서 바꿀 수 있게 둔다.
    slack_command=os.getenv("SLACK_COMMAND", "/notice").strip() or "/notice",
    # 관리자 전용 버튼(수동 발송 / 사이트 등록)을 노출할 워크스페이스.
    admin_team_id=os.getenv("SLACK_ADMIN_TEAM_ID", "").strip(),
    admin_channel_id=os.getenv("SLACK_TEST_CHANNEL_ID", "").strip(),

    db_path=os.getenv("DB_PATH", "").strip(),
    json_path=_env_path("JSON_PATH", "notice_bot/sites_info.json"),

    request_headers={  # request headers
        "User-Agent": (  # browser-like UA
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",  # preferred language
    },
    base_site=["컴인_학사공지", "컴인_교내일반소식", "컴인_사업단소식"],

    # 요약 LLM (외부 API)
    llm_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
    llm_model=os.getenv("LLM_MODEL", "claude-haiku-4-5").strip(),
    llm_timeout=_env_int("LLM_TIMEOUT_SECONDS", 60),

    # 사이버캠퍼스 (개인 계정 → DM 발송 전용)
    cyber_enabled=_env_bool("CYBER_ENABLED", False),
    cyber_user_id=os.getenv("CYBER_USER_ID", "").strip(),
    cyber_password=os.getenv("CYBER_PASSWORD", ""),
    cyber_use_cnu_auth=_env_bool("CYBER_USE_CNU_AUTH", True),
    cyber_list_limit=_env_int("CYBER_LIST_LIMIT", 20),
    cyber_dm_user_ids=_env_ids("CYBER_DM_USER_IDS"),

    # 클로드 루틴 요약 피드 (루틴이 인박스 채널에 투척 -> 봇이 읽어서 대신 발송)
    feed_enabled=_env_bool("FEED_ENABLED", False),
    feed_inbox_channel_id=os.getenv("FEED_INBOX_CHANNEL_ID", "").strip(),
    feed_inbox_author_ids=_env_ids("FEED_INBOX_AUTHOR_IDS"),
    feed_channel_ids=_env_ids("FEED_CHANNEL_IDS"),
    feed_history_limit=_env_int("FEED_HISTORY_LIMIT", 20),
)
