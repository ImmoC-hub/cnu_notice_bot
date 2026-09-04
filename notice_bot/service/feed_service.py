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

# 이 subtype만 본문이 있는 진짜 메세지다. ""는 사람이 그냥 쓴 것,
# "bot_message"는 앱(=루틴)이 올린 것.
_ACCEPTED_SUBTYPES = {"", "bot_message", "file_share", "thread_broadcast"}


def is_enabled() -> bool:
    return bool(settings.feed_enabled and settings.feed_inbox_channel_id)


def is_inbox(channel_id: str) -> bool:
    return bool(channel_id) and channel_id == settings.feed_inbox_channel_id


def is_allowed_author(author_id: str) -> bool:
    """작성자를 제한해뒀다면 그 쪽이 올린 것만 받는다.

    루틴은 사람이 아니라 클로드 앱 자격으로 올리므로, 제한을 걸 거면
    사람의 `U...`가 아니라 앱의 `B...`(bot_id)나 `A...`(app_id)를 적어야 한다.
    """
    if not settings.feed_inbox_author_ids:
        return True
    return author_id in settings.feed_inbox_author_ids


def is_readable(message: dict) -> bool:
    """읽어볼 가치가 있는 메세지인지. 편집/삭제/입장 알림 따위는 버린다.

    루틴이 올린 메세지는 사람이 아니라 앱이 쓴 것이라 subtype이 'bot_message'로
    온다. 이걸 '수정된 메세지'와 같이 취급해 버리면 루틴 요약이 영영 안 들어온다.
    """
    return str(message.get("subtype") or "") in _ACCEPTED_SUBTYPES


def author_of(message: dict) -> str:
    """사람이 올렸으면 사용자 ID, 앱이 올렸으면 봇/앱 ID."""
    return str(
        message.get("user") or message.get("bot_id") or message.get("app_id") or ""
    )


def text_of(message: dict) -> str:
    """메세지에서 글자를 모두 긁어 모은다.

    앱이 올린 메세지는 본문이 text가 아니라 attachments/blocks 안에 들어 있는
    경우가 있어서, 한 군데만 보면 빈손으로 돌아오게 된다.
    """
    parts: list[str] = []

    def walk(node) -> None:
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            for key in ("text", "fallback", "elements", "attachments", "blocks"):
                if key in node:
                    walk(node[key])

    walk(message.get("text"))
    walk(message.get("attachments"))
    walk(message.get("blocks"))
    return "\n".join(p for p in parts if p)


def _loads(text: str) -> dict | None:
    """JSON 한 덩어리를 읽어본다. 사전이 아니거나 형식이 깨졌으면 None."""
    try:
        feed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return feed if isinstance(feed, dict) else None


def extract(text: str) -> dict | None:
    """메세지 본문에서 피드 JSON을 뽑아낸다. 못 찾으면 None."""
    if not text:
        return None

    match = _FENCE.search(text)
    candidate = match.group(1) if match else text

    end = candidate.rfind("}")
    if end == -1:
        return None

    # 코드블록이 없으면 앞뒤에 인삿말이 붙어 있을 수 있으니 중괄호 범위만 잘라 쓴다.
    start = candidate.find("{")
    if start != -1 and end > start:
        feed = _loads(candidate[start : end + 1])
        if feed is not None:
            return feed

    # 루틴이 코드블록 첫 줄을 흘려 여는 중괄호가 통째로 빠지는 일이 있다.
    # 그러면 위에서 찾은 '{'는 items 안쪽 것이라 파싱이 깨진다. 앞에 하나 붙여 다시 본다.
    return _loads("{" + candidate[: end + 1].lstrip())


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


def take_new(text: str) -> tuple[str, str, list[Notice]]:
    """인박스 메세지 하나를 읽어 아직 안 보낸 항목만 돌려준다. (종류, 표시용 이름, 항목들)"""
    feed = extract(text)
    if not feed:
        return "", "", []

    kind = str(feed.get("kind") or "").strip()
    if not kind:
        return "", "", []
    label = str(feed.get("label") or kind).strip() or kind

    raw_items = feed.get("items")
    if not isinstance(raw_items, list):
        print(f"[피드] items가 배열이 아닙니다. kind={kind}")
        return kind, label, []

    items = []
    for raw in raw_items:
        notice = _to_notice(kind, raw)
        if notice is None:
            print(f"[피드] 형식이 어긋난 항목을 건너뜁니다. kind={kind}")
            continue
        items.append(notice)

    if not items:
        return kind, label, []

    return kind, label, db_manager.get_new_feed(f"feed:{kind}", items)


def forget(kind: str, items: list[Notice]) -> None:
    """보내지 못한 항목을 '보냄' 기록에서 지운다. 다음 따라잡기 때 다시 시도한다."""
    db_manager.forget_feed(f"feed:{kind}", items)
