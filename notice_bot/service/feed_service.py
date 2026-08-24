"""클로드 루틴이 슬랙 '인박스' 채널에 올린 요약을 공지 객체로 바꿔주는 계층.

루틴은 클라우드에서 돌아 이 봇에 직접 접근할 수 없다. 그래서 루틴이 비공개
채널에 아래 형태의 JSON을 한 덩어리 올려두면, 봇이 그 메세지를 받아 파싱해서
구독자에게 대신 보낸다. (봇은 이미 슬랙에 붙어 있으므로 새로 뚫을 게 없다)

    {
      "kind": "news",
      "label": "뉴스 다이제스트",
      "generated_at": "2026-08-24T08:05:00+09:00",
      "items": [
        {"id": "고유키", "title": "제목", "date": "2026-08-24",
         "summary": "슬랙 mrkdwn 본문", "url": "원문 링크(없어도 됨)"}
      ]
    }

id는 이미 보낸 항목인지 판별하는 열쇠라 반드시 있어야 하고, 항목마다 달라야 한다.
덕분에 같은 메세지를 두 번 읽어도(이벤트 + 밀린 메세지 훑기) 두 번 보내지 않는다.
"""

from __future__ import annotations

import json
import re

from config import settings
from data import db_manager
from models import Notice

# 루틴이 ```json ... ``` 코드블록으로 감싸 올리는 경우가 많다.
_FENCE = re.compile(r"```(?:json)?\s*(.+?)\s*```", re.DOTALL)


def is_enabled() -> bool:
    return bool(settings.feed_enabled and settings.feed_inbox_channel_id)


def is_inbox(channel_id: str) -> bool:
    return bool(channel_id) and channel_id == settings.feed_inbox_channel_id


def is_allowed_author(user_id: str) -> bool:
    """작성자를 제한해뒀다면 그 사람이 올린 것만 받는다."""
    if not settings.feed_inbox_author_ids:
        return True
    return user_id in settings.feed_inbox_author_ids


def extract(text: str) -> dict | None:
    """메세지 본문에서 피드 JSON을 뽑아낸다. 못 찾으면 None."""
    if not text:
        return None

    match = _FENCE.search(text)
    candidate = match.group(1) if match else text

    # 코드블록이 없으면 앞뒤에 인삿말이 붙어 있을 수 있으니 중괄호 범위만 잘라 쓴다.
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end <= start:
        return None

    try:
        feed = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return None

    return feed if isinstance(feed, dict) else None


def _to_notice(kind: str, raw: dict) -> Notice | None:
    """피드 항목 하나를 Notice로 바꾼다. 형식이 어긋나면 None."""
    if not isinstance(raw, dict):
        return None

    item_id = str(raw.get("id") or "").strip()
    title = str(raw.get("title") or "").strip()
    summary = str(raw.get("summary") or "").strip()
    if not (item_id and title and summary):
        return None

    # 중복 발송 판정 열쇠는 원문 URL이 아니라 항목 id다.
    # (뉴스 다이제스트처럼 원문이 여러 개라 대표 URL이 없는 항목도 있다)
    notice = Notice(
        url=f"feed:{kind}:{item_id}",
        site_url=f"feed:{kind}",
        title=title,
        date=str(raw.get("date") or "").strip(),
    )
    # '원문 보기' 버튼에 쓸 링크. 없으면 버튼을 달지 않는다.
    notice.link = str(raw.get("url") or "").strip() or None
    notice.content = summary
    notice.images = []
    notice.files = []
    return notice


def take_new(text: str) -> tuple[str, list[Notice]]:
    """인박스 메세지 하나를 읽어 아직 안 보낸 항목만 돌려준다. (표시용 이름, 항목들)"""
    feed = extract(text)
    if not feed:
        return "", []

    kind = str(feed.get("kind") or "").strip()
    if not kind:
        return "", []
    label = str(feed.get("label") or kind).strip() or kind

    raw_items = feed.get("items")
    if not isinstance(raw_items, list):
        print(f"[피드] items가 배열이 아닙니다. kind={kind}")
        return label, []

    items = []
    for raw in raw_items:
        notice = _to_notice(kind, raw)
        if notice is None:
            print(f"[피드] 형식이 어긋난 항목을 건너뜁니다. kind={kind}")
            continue
        items.append(notice)

    if not items:
        return label, []

    return label, db_manager.get_new_feed(f"feed:{kind}", items)
