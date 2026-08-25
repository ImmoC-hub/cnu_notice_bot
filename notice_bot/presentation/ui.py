"""슬랙 Block Kit 화면 조립기.

디스코드의 Embed/View가 하던 일을 여기서 blocks(JSON)로 만든다.
슬랙 API 호출은 하지 않고 순수하게 자료구조만 돌려주므로, 화면을 바꿀 때
slack_bot.py를 건드릴 일이 없다.
"""

from __future__ import annotations

import html
import re

from config import settings
from models import Notice

# ===== 액션 ID (버튼/셀렉트를 구분하는 키) =====
ACT_OPEN_PANEL = "open_panel"
ACT_SUBSCRIBE_OPEN = "subscribe_open"
ACT_SUBSCRIBE_SELECT = "subscribe_select"
ACT_BASE_CHANNEL_OPEN = "base_channel_open"
ACT_BASE_CHANNEL_SELECT = "base_channel_select"
ACT_SITE_CHANNEL_OPEN = "site_channel_open"
ACT_SHOW_STATUS = "show_status"
ACT_REGISTER_TEAM = "register_team"
ACT_SHOW_HELP = "show_help"
ACT_SEND_NOW = "send_now"
ACT_REGISTER_SITE_OPEN = "register_site_open"
ACT_NOTICE_LINK = "notice_link"

VIEW_SITE_CHANNEL = "site_channel_submit"
VIEW_REGISTER_SITE = "register_site_submit"

# 슬랙 제한: section 텍스트 3000자, header 150자
_SECTION_LIMIT = 2800
_HEADER_LIMIT = 150


def shorten(text: str, limit: int) -> str:
    text = text or ""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def to_mrkdwn(text: str) -> str:
    """크롤러가 만든 디스코드식 마크다운을 슬랙 mrkdwn으로 바꾼다.

    슬랙은 볼드가 별 하나(*)이고 헤딩(#)을 지원하지 않으며,
    &, <, > 는 반드시 이스케이프해야 한다.
    """
    text = html.unescape(text or "")
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # **굵게** -> *굵게*
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text, flags=re.DOTALL)
    # "# 제목" -> "*제목*"
    text = re.sub(r"^\s*#{1,6}\s*(.+)$", r"*\1*", text, flags=re.MULTILINE)
    # 빈 줄이 세 줄 이상 이어지면 두 줄로 줄인다.
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _link(url: str, label: str) -> str:
    return f"<{url}|{label}>"


# ===== 공지 =====

def notice_blocks(
    notice: Notice, site_name: str, *, attachment_count: int = 0
) -> list[dict]:
    body = to_mrkdwn(notice.content or "")
    if not body:
        body = "_본문을 가져오지 못했습니다. 원문을 확인해주세요._"
    body = shorten(body, _SECTION_LIMIT)

    blocks: list[dict] = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": shorten(notice.title, _HEADER_LIMIT),
                "emoji": True,
            },
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"*{site_name}*  ·  {notice.date}"}
            ],
        },
        {"type": "section", "text": {"type": "mrkdwn", "text": body}},
    ]

    if attachment_count:
        blocks.append(
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"🖼 첨부 이미지 {attachment_count}장은 이 메세지의 스레드에 있습니다.",
                    }
                ],
            }
        )

    blocks.append(
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "원문 보기", "emoji": True},
                    "url": notice.url,
                    "action_id": ACT_NOTICE_LINK,
                }
            ],
        }
    )
    blocks.append({"type": "divider"})
    return blocks


def notice_fallback(notice: Notice, site_name: str) -> str:
    """알림 미리보기/접근성용 평문."""
    return f"[{site_name}] {notice.title}"


# ===== 패널 =====

# ===== 루틴 요약 피드 =====

# 슬랙은 한 메세지에 블록 50개까지. 본문이 아무리 길어도 이 정도면 넘친다.
_MAX_FEED_SECTIONS = 8


def _split_sections(text: str, limit: int) -> list[str]:
    """긴 본문을 section 글자수 제한에 맞춰 자른다. 되도록 줄 단위로 끊는다."""
    chunks: list[str] = []
    buffer = ""

    for line in text.split("\n"):
        # 한 줄 자체가 제한을 넘으면 그 줄만 통째로 잘라 넣는다.
        while len(line) > limit:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.append(line[:limit])
            line = line[limit:]

        candidate = f"{buffer}\n{line}" if buffer else line
        if len(candidate) > limit:
            chunks.append(buffer)
            buffer = line
        else:
            buffer = candidate

    if buffer:
        chunks.append(buffer)
    return chunks or [""]


def feed_blocks(notice: Notice, label: str) -> list[dict]:
    """루틴이 만든 요약 한 건을 메세지로 만든다.

    공지와 달리 본문이 길 수 있어서(뉴스 다이제스트 등) 잘라내지 않고
    여러 개의 section으로 나눠 담는다.
    """
    body = to_mrkdwn(notice.content or "")
    sections = _split_sections(body, _SECTION_LIMIT)[:_MAX_FEED_SECTIONS]

    context = f"*{label}*"
    if notice.date:
        context += f"  ·  {notice.date}"

    blocks: list[dict] = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": shorten(notice.title, _HEADER_LIMIT),
                "emoji": True,
            },
        },
        {"type": "context", "elements": [{"type": "mrkdwn", "text": context}]},
    ]
    blocks += [
        {"type": "section", "text": {"type": "mrkdwn", "text": chunk}}
        for chunk in sections
    ]

    link = getattr(notice, "link", None)
    if link:
        blocks.append(
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "원문 보기", "emoji": True},
                        "url": link,
                        "action_id": ACT_NOTICE_LINK,
                    }
                ],
            }
        )

    return blocks


def feed_fallback(notice: Notice, label: str) -> str:
    return f"[{label}] {notice.title}"


def _button(text: str, action_id: str, *, style: str | None = None) -> dict:
    btn = {
        "type": "button",
        "text": {"type": "plain_text", "text": text, "emoji": True},
        "action_id": action_id,
    }
    if style:
        btn["style"] = style
    return btn


def panel_blocks(status: dict | None, *, is_admin: bool) -> list[dict]:
    if status is None:
        summary = (
            "이 워크스페이스는 아직 등록되어 있지 않습니다.\n"
            "아래 *워크스페이스 등록*을 눌러 시작해주세요."
        )
    else:
        on = [s["site_name"] for s in status["subscriptions"] if s["enabled"]]
        summary = (
            f"기본 채널 : <#{status['channel_id']}>\n"
            f"공지 수신 : {'켜짐' if status['agreement'] else '꺼짐'}\n"
            f"구독 중인 사이트 : {len(on)}개"
        )

    blocks: list[dict] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "📢 충남대 공지봇", "emoji": True},
        },
        {"type": "section", "text": {"type": "mrkdwn", "text": summary}},
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": "매일 09시 / 12시 / 15시 / 18시에 새 공지를 확인합니다."}
            ],
        },
        {"type": "divider"},
        {
            "type": "actions",
            "elements": [
                _button("📋 구독 설정", ACT_SUBSCRIBE_OPEN, style="primary"),
                _button("#️⃣ 기본 채널", ACT_BASE_CHANNEL_OPEN),
                _button("🔀 사이트별 채널", ACT_SITE_CHANNEL_OPEN),
            ],
        },
        {
            "type": "actions",
            "elements": [
                _button("ℹ️ 현재 설정", ACT_SHOW_STATUS),
                _button("✅ 워크스페이스 등록", ACT_REGISTER_TEAM),
                _button("❓ 도움말", ACT_SHOW_HELP),
            ],
        },
    ]

    if is_admin:
        blocks.append(
            {
                "type": "actions",
                "elements": [
                    _button("🚀 지금 발송", ACT_SEND_NOW, style="danger"),
                    _button("🧩 사이트 등록", ACT_REGISTER_SITE_OPEN),
                ],
            }
        )

    return blocks


def subscribe_blocks(site_names: list[str], enabled: list[str]) -> list[dict]:
    options = [
        {
            "text": {"type": "plain_text", "text": shorten(name, 75), "emoji": True},
            "value": name,
        }
        for name in site_names[:100]  # 슬랙 셀렉트 옵션 상한
    ]
    chosen = [o for o in options if o["value"] in set(enabled)]

    element = {
        "type": "multi_static_select",
        "placeholder": {"type": "plain_text", "text": "받을 사이트를 고르세요", "emoji": True},
        "options": options,
        "action_id": ACT_SUBSCRIBE_SELECT,
    }
    # initial_options는 비어 있으면 슬랙이 400을 낸다.
    if chosen:
        element["initial_options"] = chosen

    # 멀티 셀렉트는 actions 블록에 넣을 수 없다. (슬랙이 invalid_blocks로 거부하는데
    # respond()는 그 400을 삼켜버려서 '버튼이 먹통'으로만 보인다) section의
    # accessory 자리에 달아야 한다.
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*📋 구독 설정*\n고른 사이트만 공지를 받습니다. 선택을 바꾸면 바로 저장됩니다.",
            },
            "accessory": element,
        },
        {"type": "actions", "elements": [_button("⬅️ 패널로", ACT_OPEN_PANEL)]},
    ]


def base_channel_blocks(current_channel_id: str | None) -> list[dict]:
    element = {
        "type": "conversations_select",
        "placeholder": {"type": "plain_text", "text": "채널을 고르세요", "emoji": True},
        "filter": {"include": ["public", "private"], "exclude_bot_users": True},
        "action_id": ACT_BASE_CHANNEL_SELECT,
    }
    if current_channel_id:
        element["initial_conversation"] = current_channel_id

    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    "*#️⃣ 기본 채널 변경*\n"
                    "공지를 받을 기본 채널입니다. 봇이 들어가 있는 채널만 발송됩니다."
                ),
            },
        },
        {"type": "actions", "elements": [element]},
        {"type": "actions", "elements": [_button("⬅️ 패널로", ACT_OPEN_PANEL)]},
    ]


def status_blocks(status: dict | None) -> list[dict]:
    if status is None:
        return info_blocks("등록된 워크스페이스가 아닙니다. 먼저 *워크스페이스 등록*을 눌러주세요.")

    lines = [
        f"*워크스페이스* : `{status['team_id']}`",
        f"*기본 채널* : <#{status['channel_id']}>",
        f"*공지 수신* : {'켜짐' if status['agreement'] else '꺼짐'}",
        "",
    ]
    for s in sorted(status["subscriptions"], key=lambda x: x["site_name"]):
        mark = "✅" if s["enabled"] else "⬜"
        lines.append(f"{mark} *{s['site_name']}* → <#{s['channel_id']}>")

    return [
        {"type": "section", "text": {"type": "mrkdwn", "text": shorten("\n".join(lines), _SECTION_LIMIT)}},
        {"type": "actions", "elements": [_button("⬅️ 패널로", ACT_OPEN_PANEL)]},
    ]


def help_blocks() -> list[dict]:
    text = (
        "*충남대 공지봇 사용법*\n\n"
        f"• `{settings.slack_command}` 또는 봇을 멘션하면 패널이 열립니다.\n"
        "• *구독 설정* : 어떤 사이트의 공지를 받을지 고릅니다.\n"
        "• *기본 채널* : 공지를 받을 채널을 정합니다.\n"
        "• *사이트별 채널* : 사이트마다 다른 채널로 보냅니다.\n"
        "• *현재 설정* : 지금 설정을 확인합니다.\n\n"
        "공지는 매일 *09 / 12 / 15 / 18시*에 확인해서 새 글만 보냅니다.\n"
        "봇을 채널에 초대(`/invite`)해야 그 채널로 보낼 수 있습니다."
    )
    return [
        {"type": "section", "text": {"type": "mrkdwn", "text": text}},
        {"type": "actions", "elements": [_button("⬅️ 패널로", ACT_OPEN_PANEL)]},
    ]


def welcome_blocks() -> list[dict]:
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    "👋 *충남대 공지봇*을 초대해주셔서 고맙습니다.\n"
                    f"이 채널을 기본 채널로 등록했습니다. `{settings.slack_command}` 로 설정을 바꿀 수 있습니다."
                ),
            },
        }
    ]


def info_blocks(message: str) -> list[dict]:
    return [{"type": "section", "text": {"type": "mrkdwn", "text": message}}]


def result_blocks(message: str, *, ok: bool = True) -> list[dict]:
    icon = "✅" if ok else "⚠️"
    return [
        {"type": "section", "text": {"type": "mrkdwn", "text": f"{icon} {message}"}},
        {"type": "actions", "elements": [_button("⬅️ 패널로", ACT_OPEN_PANEL)]},
    ]


# ===== 모달 =====

BLK_SITE = "blk_site"
BLK_CHANNEL = "blk_channel"
BLK_SITE_NAME = "blk_site_name"
BLK_LIST_URL = "blk_list_url"
BLK_DETAIL_URL = "blk_detail_url"


def site_channel_modal(site_names: list[str]) -> dict:
    return {
        "type": "modal",
        "callback_id": VIEW_SITE_CHANNEL,
        "title": {"type": "plain_text", "text": "사이트별 채널", "emoji": True},
        "submit": {"type": "plain_text", "text": "저장", "emoji": True},
        "close": {"type": "plain_text", "text": "취소", "emoji": True},
        "blocks": [
            {
                "type": "input",
                "block_id": BLK_SITE,
                "label": {"type": "plain_text", "text": "사이트", "emoji": True},
                "element": {
                    "type": "static_select",
                    "action_id": "value",
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": shorten(name, 75), "emoji": True},
                            "value": name,
                        }
                        for name in site_names[:100]
                    ],
                },
            },
            {
                "type": "input",
                "block_id": BLK_CHANNEL,
                "label": {"type": "plain_text", "text": "보낼 채널", "emoji": True},
                "element": {
                    "type": "conversations_select",
                    "action_id": "value",
                    "filter": {"include": ["public", "private"], "exclude_bot_users": True},
                },
            },
        ],
    }


def register_site_modal() -> dict:
    return {
        "type": "modal",
        "callback_id": VIEW_REGISTER_SITE,
        "title": {"type": "plain_text", "text": "새 공지 사이트 등록", "emoji": True},
        "submit": {"type": "plain_text", "text": "등록", "emoji": True},
        "close": {"type": "plain_text", "text": "취소", "emoji": True},
        "blocks": [
            {
                "type": "input",
                "block_id": BLK_SITE_NAME,
                "label": {"type": "plain_text", "text": "사이트 이름", "emoji": True},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "value",
                    "placeholder": {"type": "plain_text", "text": "예: 컴인_학사공지"},
                },
            },
            {
                "type": "input",
                "block_id": BLK_LIST_URL,
                "label": {"type": "plain_text", "text": "목록 페이지 주소", "emoji": True},
                "element": {"type": "plain_text_input", "action_id": "value"},
            },
            {
                "type": "input",
                "block_id": BLK_DETAIL_URL,
                "label": {"type": "plain_text", "text": "게시글 하나의 주소", "emoji": True},
                "element": {"type": "plain_text_input", "action_id": "value"},
                "hint": {
                    "type": "plain_text",
                    "text": "목록에서 아무 글이나 열고 주소창을 그대로 붙여넣으세요.",
                },
            },
        ],
    }


def modal_result(title: str, message: str) -> dict:
    """모달 제출 결과를 같은 창에 띄운다."""
    return {
        "type": "modal",
        "title": {"type": "plain_text", "text": shorten(title, 24), "emoji": True},
        "close": {"type": "plain_text", "text": "닫기", "emoji": True},
        "blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": message}}],
    }


def view_value(view: dict, block_id: str) -> str | None:
    """모달 제출 payload에서 값 하나를 꺼낸다."""
    state = (view.get("state") or {}).get("values") or {}
    field = (state.get(block_id) or {}).get("value") or {}

    if "value" in field and field.get("type") == "plain_text_input":
        return (field.get("value") or "").strip()
    if field.get("type") == "static_select":
        return ((field.get("selected_option") or {}).get("value")) or None
    if field.get("type") == "conversations_select":
        return field.get("selected_conversation")
    return None
