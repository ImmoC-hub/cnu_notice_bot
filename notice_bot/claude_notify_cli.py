from __future__ import annotations

import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

from data import db_manager
from service import notices_service


def fetch():
    db_manager.init_db()
    notices_service.init_bot()
    pending = notices_service.get_pending_claude_notices()
    print(json.dumps(
        [
            {
                "url": n.url,
                "title": n.title,
                "date": n.date,
                "content": (n.content or "")[:3000],
            }
            for n in pending
        ],
        ensure_ascii=False,
    ))


def mark(urls: list[str]):
    db_manager.init_db()
    db_manager.mark_notified_claude(urls)
    print(f"{len(urls)}건 발송 완료 표시")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python claude_notify_cli.py fetch | mark <url...>")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "fetch":
        fetch()
    elif cmd == "mark":
        mark(sys.argv[2:])
    else:
        print(f"알 수 없는 명령: {cmd}")
        sys.exit(1)
