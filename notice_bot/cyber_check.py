"""사이버캠퍼스 계정/연결 점검 스크립트.

    python notice_bot/cyber_check.py

봇을 띄우지 않고 .env의 계정으로 로그인과 공지 조회만 해본다.
DB에는 아무것도 쓰지 않는다.
"""

from __future__ import annotations

import sys

sys.stdout.reconfigure(encoding="utf-8")

from data import cyber_crawler


if __name__ == "__main__":
    try:
        cyber_crawler.check()
    except cyber_crawler.CyberError as exc:
        print(f"실패: {exc}")
        sys.exit(1)
