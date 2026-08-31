import os
from pathlib import Path

from models import Setting
from dotenv import load_dotenv

# notice_bot/ 디렉터리. 실행 위치(systemd의 WorkingDirectory 등)에 휘둘리지 않게
# .env 와 기본 데이터 파일 위치를 여기에 못박는다.
_HERE = Path(__file__).resolve().parent

load_dotenv(_HERE / ".env")

# 불리언 환경변수에서 참으로 인정하는 값들.
_TRUE = ("1", "true", "y", "yes", "on")


settings = Setting(
    slack_bot_token=os.getenv("SLACK_BOT_TOKEN", "").strip(),
    slack_app_token=os.getenv("SLACK_APP_TOKEN", "").strip(),
    # 슬랙 앱 설정에 등록한 슬래시 명령 이름. 한글 명령이 막히는 경우가 있어
    # 코드에 박지 않고 .env에서 바꿀 수 있게 둔다.
    slack_command=os.getenv("SLACK_COMMAND", "").strip() or "/notice",
    # 관리자 전용 버튼(수동 발송 / 사이트 등록)을 노출할 워크스페이스.
    admin_team_id=os.getenv("SLACK_ADMIN_TEAM_ID", "").strip(),
    admin_channel_id=os.getenv("SLACK_TEST_CHANNEL_ID", "").strip(),

    db_path=os.getenv("DB_PATH", "").strip(),
    json_path=os.getenv("JSON_PATH", "").strip() or str(_HERE / "sites_info.json"),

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
    llm_model=os.getenv("LLM_MODEL", "").strip() or "claude-haiku-4-5",
    llm_timeout=int(os.getenv("LLM_TIMEOUT_SECONDS", "").strip() or 60),

    # 사이버캠퍼스 (개인 계정 → 지정 채널 발송)
    cyber_enabled=os.getenv("CYBER_ENABLED", "off").strip().lower() in _TRUE,
    cyber_user_id=os.getenv("CYBER_USER_ID", "").strip(),
    cyber_password=os.getenv("CYBER_PASSWORD", ""),
    cyber_use_cnu_auth=os.getenv("CYBER_USE_CNU_AUTH", "on").strip().lower() in _TRUE,
    cyber_list_limit=int(os.getenv("CYBER_LIST_LIMIT", "").strip() or 20),
    # 공지를 받을 채널 (C... / 봇이 그 채널에 들어가 있어야 한다)
    cyber_notice_channel_id=os.getenv("CYBER_NOTICE_CHANNEL_ID", "").strip(),
    # 과제를 받을 채널. 비워두면 위의 공지 채널로 같이 나간다.
    cyber_homework_channel_id=os.getenv("CYBER_HOMEWORK_CHANNEL_ID", "").strip(),

    # 클로드 루틴 요약 피드 (루틴이 인박스 채널에 투척 -> 봇이 읽어서 대신 발송)
    feed_enabled=os.getenv("FEED_ENABLED", "off").strip().lower() in _TRUE,
    feed_inbox_channel_id=os.getenv("FEED_INBOX_CHANNEL_ID", "").strip(),
    feed_inbox_author_ids=[s for s in os.getenv("FEED_INBOX_AUTHOR_IDS", "").replace(" ", "").split(",") if s],
    feed_channel_ids=[s for s in os.getenv("FEED_CHANNEL_IDS", "").replace(" ", "").split(",") if s],
    feed_channel_ids_by_kind={
        kind: ids
        for kind in ("news", "scholarship")
        if (ids := [s for s in os.getenv(f"FEED_CHANNEL_IDS_{kind.upper()}", "").replace(" ", "").split(",") if s])
    },
    feed_history_limit=int(os.getenv("FEED_HISTORY_LIMIT", "").strip() or 20),
)
