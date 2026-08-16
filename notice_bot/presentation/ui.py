"""디스코드 GUI(임베드 + 버튼/셀렉트/모달) 모음.

- 임베드 빌더: 발송 메세지와 명령어 응답을 꾸미는 용도
- 뷰/모달: `/메뉴`에서 버튼으로 기능을 사용하는 용도
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime

import aiohttp
import discord

from config import settings
from service import guilds_service, site_registration_service, subscriptions_service

# ======================= 스타일 =======================

BRAND_COLOR = discord.Color.from_str("#1D4ED8")
SUCCESS_COLOR = discord.Color.from_str("#22C55E")
ERROR_COLOR = discord.Color.from_str("#F04747")
INFO_COLOR = discord.Color.from_str("#0EA5E9")

NOTICE_PALETTE = [
    discord.Color.from_str(code)
    for code in ("#1D4ED8", "#0EA5E9", "#8B5CF6", "#F59E0B", "#10B981", "#EC4899")
]

FOOTER = "충남대 컴퓨터인공지능학부 공지봇"
DIVIDER = "━━━━━━━━━━━━━━━━━━━━"

# 서비스 계층이 문자열로 결과를 돌려주므로, 아래 단어가 있으면 실패로 간주한다.
_FAIL_HINTS = ("실패", "오류", "아닙니다", "잘못", "없습니다", "찾지 못", "비었")


def _shorten(text: str, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _site_color(site_name: str) -> discord.Color:
    return NOTICE_PALETTE[hash(site_name) % len(NOTICE_PALETTE)]


def _embed(title: str, description: str, color: discord.Color) -> discord.Embed:
    embed = discord.Embed(
        title=title,
        description=_shorten(description, 4000),
        color=color,
    )
    embed.set_footer(text=FOOTER)
    return embed


def success_embed(description: str, title: str = "✅ 완료") -> discord.Embed:
    return _embed(title, description, SUCCESS_COLOR)


def error_embed(description: str, title: str = "⚠️ 확인이 필요합니다") -> discord.Embed:
    return _embed(title, description, ERROR_COLOR)


def info_embed(description: str, title: str = "ℹ️ 안내") -> discord.Embed:
    return _embed(title, description, INFO_COLOR)


def service_embed(message: str, title_ok: str = "✅ 완료") -> discord.Embed:
    """서비스가 돌려준 문장을 성공/실패에 맞는 임베드로 감싼다."""
    if any(hint in message for hint in _FAIL_HINTS):
        return error_embed(message)
    return success_embed(message, title_ok)


# ======================= 공지 임베드 =======================


def notice_embed(
    notice,
    site_name: str,
    *,
    image_filename: str | None = None,
    attachment_count: int = 0,
) -> discord.Embed:
    """크롤링한 공지 하나를 카드 형태로 만든다."""
    content = (notice.content or "").strip()
    if len(content) > 1500:
        content = (
            content[:1500].rstrip()
            + " …\n\n*본문이 길어 일부만 표시합니다. 아래 버튼으로 원문을 확인해주세요.*"
        )
    if not content:
        content = "*본문 미리보기가 없습니다. 첨부 이미지 또는 원문을 확인해주세요.*"

    embed = discord.Embed(
        title=_shorten(notice.title, 240),
        url=notice.url,
        description=content,
        color=_site_color(site_name),
    )
    embed.set_author(name=f"📢 {site_name}")
    embed.add_field(name="🗓️ 등록일", value=notice.date or "-", inline=True)
    embed.add_field(name="🔗 원문", value=f"[바로가기]({notice.url})", inline=True)
    if attachment_count:
        embed.add_field(name="🖼️ 첨부", value=f"이미지 {attachment_count}장", inline=True)
    if image_filename:
        embed.set_image(url=f"attachment://{image_filename}")
    embed.set_footer(text=FOOTER)
    embed.timestamp = discord.utils.utcnow()
    return embed


class NoticeLinkView(discord.ui.View):
    """공지 메세지에 붙는 링크 버튼(만료 없음)."""

    def __init__(self, url: str):
        super().__init__(timeout=None)
        self.add_item(discord.ui.Button(label="원문 보기", emoji="🔗", url=url))


# ======================= 안내 임베드 =======================


def welcome_embed() -> discord.Embed:
    embed = discord.Embed(
        title="👋 충남대 컴퓨터인공지능학부 공지봇입니다!",
        description=(
            "학부 공지를 크롤링해 요약과 함께 전달해 드립니다.\n"
            f"{DIVIDER}\n"
            "**⏰ 알림 시각** · 매일 09:00 / 12:00 / 15:00 / 18:00\n"
            "**🎛️ 시작하기** · `/메뉴` 를 입력하면 버튼으로 모든 설정을 할 수 있어요.\n"
            "**📖 명령어** · `/명령어` 로 전체 목록을 볼 수 있어요."
        ),
        color=BRAND_COLOR,
    )
    embed.set_footer(text=FOOTER)
    return embed


def help_embed() -> discord.Embed:
    sites = list(settings.site_list or [])
    site_text = "\n".join(f"• {name}" for name in sites) or "등록된 사이트가 없습니다."

    embed = discord.Embed(
        title="📖 명령어 안내",
        description="버튼으로 한 번에 설정하려면 `/메뉴` 를 사용해주세요.",
        color=BRAND_COLOR,
    )
    embed.add_field(
        name="🎛️ 기본",
        value=(
            "**/메뉴** · 버튼 패널 열기\n"
            "**/공지** · 사이트별 공지 수신 설정\n"
            "**/사용자정보** · 현재 서버 설정 확인\n"
            "**/사용자등록** · 자동 등록 실패 시 수동 등록"
        ),
        inline=False,
    )
    embed.add_field(
        name="📺 채널",
        value=(
            "**/기본채널변경** · 공지를 받을 기본 채널 변경\n"
            "**/개별채널변경** · 사이트별 수신 채널 지정"
        ),
        inline=False,
    )
    embed.add_field(
        name="📅 구글 캘린더",
        value="**/구글연동** · 구글 계정 연동\n**/일정추가** · 캘린더에 일정 추가",
        inline=False,
    )
    embed.add_field(
        name="🛠️ 관리자 (테스트 서버 전용)",
        value="**/공지발송** · 수동 발송\n**/사이트등록** · 새 공지 사이트 등록",
        inline=False,
    )
    embed.add_field(name="🌐 등록된 사이트", value=_shorten(site_text, 1000), inline=False)
    embed.set_footer(text=FOOTER)
    return embed


def panel_embed(guild: discord.Guild, status: dict | None) -> discord.Embed:
    embed = discord.Embed(
        title="🎛️ 공지봇 제어판",
        description=(
            "아래 버튼으로 기능을 사용할 수 있습니다.\n"
            "*이 패널은 3분 후 만료되며, `/메뉴`로 다시 열 수 있어요.*"
        ),
        color=BRAND_COLOR,
    )

    if status is None:
        embed.add_field(
            name="⚠️ 등록되지 않은 서버",
            value="먼저 **🧾 서버 등록** 버튼을 눌러주세요.",
            inline=False,
        )
    else:
        enabled = [s for s in status["subscriptions"] if s["enabled"]]
        embed.add_field(
            name="📡 공지 수신",
            value="🔔 받는 중" if status["agreement"] else "🔕 받지 않는 중",
            inline=True,
        )
        embed.add_field(name="📺 기본 채널", value=f"<#{status['channel_id']}>", inline=True)
        embed.add_field(
            name="📄 구독 사이트",
            value=f"{len(enabled)} / {len(status['subscriptions'])} 개",
            inline=True,
        )

    embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
    embed.set_footer(text=FOOTER)
    return embed


def guild_info_embed(guild: discord.Guild, status: dict) -> discord.Embed:
    subscriptions = status["subscriptions"]
    on_lines = [
        f"🔔 **{s['site_name']}** → <#{s['channel_id']}>" for s in subscriptions if s["enabled"]
    ]
    off_lines = [f"🔕 {s['site_name']}" for s in subscriptions if not s["enabled"]]

    embed = discord.Embed(
        title="📋 서버 설정 정보",
        description=f"**{guild.name}**",
        color=INFO_COLOR,
    )
    embed.add_field(
        name="📡 전체 수신 여부",
        value="🔔 받는 중" if status["agreement"] else "🔕 받지 않는 중",
        inline=True,
    )
    embed.add_field(name="📺 기본 채널", value=f"<#{status['channel_id']}>", inline=True)
    embed.add_field(name="🆔 서버 ID", value=f"`{status['guild_id']}`", inline=True)
    embed.add_field(
        name=f"✅ 수신 중인 사이트 ({len(on_lines)})",
        value=_shorten("\n".join(on_lines), 1000) or "없음",
        inline=False,
    )
    embed.add_field(
        name=f"⛔ 수신하지 않는 사이트 ({len(off_lines)})",
        value=_shorten("\n".join(off_lines), 1000) or "없음",
        inline=False,
    )
    embed.set_footer(text=FOOTER)
    return embed


# ======================= 구글 캘린더 요청 =======================


async def request_add_event(
    user_id: int | str,
    title: str,
    day: str,
    clock: str,
    duration_minutes: int = 60,
) -> tuple[bool, str]:
    """웹 API에 일정 추가를 요청하고 (성공여부, 안내문)을 돌려준다."""
    payload = {
        "user_id": str(user_id),
        "title": title.strip(),
        "date": day.strip(),
        "time": clock.strip(),
        "duration_minutes": str(duration_minutes),
    }
    url = f"{settings.web_url.rstrip('/')}/api/create_event"

    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, json=payload) as resp:
                status = resp.status
                try:
                    data = await resp.json(content_type=None)
                except Exception:
                    data = {"raw": await resp.text()}
    except aiohttp.ClientError as exc:
        return False, f"서버 연결 오류: `{type(exc).__name__}`\n{exc}"

    if status == 200 and isinstance(data, dict) and data.get("ok"):
        message = (
            f"**{payload['title']}**\n"
            f"🗓️ {payload['date']} ⏰ {payload['time']} (약 {duration_minutes}분)"
        )
        link = data.get("htmlLink")
        if link:
            message += f"\n\n[📅 캘린더에서 보기]({link})"
        return True, message

    if status == 401:
        return False, "구글 계정이 연동되어 있지 않습니다. 먼저 **🔗 구글 연동**을 진행해주세요."

    return False, f"일정 추가에 실패했습니다.\nstatus=`{status}`\n```{_shorten(str(data), 500)}```"


def validate_datetime(day: str, clock: str) -> str | None:
    """형식이 잘못됐으면 안내문을, 정상이면 None을 돌려준다."""
    try:
        date.fromisoformat(day.strip())
        datetime.strptime(clock.strip(), "%H:%M")
    except ValueError:
        return "날짜/시간 형식이 올바르지 않습니다.\n예) 날짜 `2026-03-04` · 시간 `14:30`"
    return None


# ======================= 공용 컴포넌트 =======================


def _site_options(include_all: bool = False) -> list[discord.SelectOption]:
    sites = list(settings.site_list or [])
    options: list[discord.SelectOption] = []
    if include_all:
        options.append(
            discord.SelectOption(
                label="전체", value="전체", emoji="🌐", description="서버 전체 수신 여부를 한 번에 변경"
            )
        )
    limit = 25 - len(options)
    for name in sites[:limit]:
        options.append(discord.SelectOption(label=_shorten(name, 100), value=name, emoji="📄"))
    return options


class GuardedView(discord.ui.View):
    """명령어를 실행한 사람만 조작할 수 있고, 만료되면 버튼이 잠기는 뷰."""

    def __init__(self, author_id: int, *, timeout: float = 180):
        super().__init__(timeout=timeout)
        self.author_id = author_id
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                embed=error_embed("이 패널은 명령어를 실행한 사람만 사용할 수 있어요.\n`/메뉴`로 직접 열어주세요."),
                ephemeral=True,
            )
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            if isinstance(item, (discord.ui.Button, discord.ui.Select)) and not getattr(item, "url", None):
                item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


# ======================= 공지 수신 설정 =======================


class _SiteMultiSelect(discord.ui.Select):
    def __init__(self, parent: "SubscribeView"):
        options = _site_options(include_all=True)
        super().__init__(
            placeholder="설정할 사이트를 선택하세요 (여러 개 선택 가능)",
            min_values=1,
            max_values=len(options),
            options=options,
            row=0,
        )
        self.parent_view = parent

    async def callback(self, interaction: discord.Interaction):
        self.parent_view.selected = list(self.values)
        for child in self.parent_view.children:
            if isinstance(child, discord.ui.Button):
                child.disabled = False
        picked = "\n".join(f"• {v}" for v in self.values)
        await interaction.response.edit_message(
            embed=info_embed(
                f"선택한 사이트\n{picked}\n\n아래에서 **받기 / 안받기**를 눌러주세요.",
                title="🔔 공지 수신 설정",
            ),
            view=self.parent_view,
        )


class SubscribeView(GuardedView):
    def __init__(self, author_id: int, guild_id: int):
        super().__init__(author_id)
        self.guild_id = guild_id
        self.selected: list[str] = []
        self.add_item(_SiteMultiSelect(self))

    @discord.ui.button(label="받기", emoji="🔔", style=discord.ButtonStyle.success, row=1, disabled=True)
    async def enable(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._apply(interaction, True)

    @discord.ui.button(label="안받기", emoji="🔕", style=discord.ButtonStyle.secondary, row=1, disabled=True)
    async def disable(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._apply(interaction, False)

    async def _apply(self, interaction: discord.Interaction, agree: bool):
        if not self.selected:
            await interaction.response.send_message(
                embed=error_embed("먼저 사이트를 선택해주세요."), ephemeral=True
            )
            return

        lines: list[str] = []
        for name in self.selected:
            if name == "전체":
                result = guilds_service.want_message(self.guild_id, agree)
                lines.append(f"🌐 **전체** · {result}")
            else:
                result = subscriptions_service.subscribe(self.guild_id, name, agree)
                lines.append(f"📄 **{name}** · {result}")

        embed = success_embed(
            "\n".join(lines),
            title="🔔 공지를 받도록 설정했어요" if agree else "🔕 공지를 받지 않도록 설정했어요",
        )
        await interaction.response.edit_message(embed=embed, view=self)


# ======================= 채널 설정 =======================


class _BaseChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, parent: "BaseChannelView"):
        super().__init__(
            channel_types=[discord.ChannelType.text],
            placeholder="기본 공지 채널을 선택하세요",
            row=0,
        )
        self.parent_view = parent

    async def callback(self, interaction: discord.Interaction):
        channel = self.values[0]
        message = guilds_service.set_base_channel(self.parent_view.guild_id, channel.id)
        embed = service_embed(message, title_ok="📺 기본 채널을 변경했어요")
        embed.add_field(name="설정된 채널", value=f"<#{channel.id}>", inline=False)
        await interaction.response.edit_message(embed=embed, view=self.parent_view)


class BaseChannelView(GuardedView):
    def __init__(self, author_id: int, guild_id: int):
        super().__init__(author_id)
        self.guild_id = guild_id
        self.add_item(_BaseChannelSelect(self))


class _SiteSingleSelect(discord.ui.Select):
    def __init__(self, parent: "SiteChannelView"):
        super().__init__(
            placeholder="1️⃣ 사이트를 선택하세요",
            min_values=1,
            max_values=1,
            options=_site_options(),
            row=0,
        )
        self.parent_view = parent

    async def callback(self, interaction: discord.Interaction):
        self.parent_view.site_name = self.values[0]
        self.placeholder = f"1️⃣ {self.values[0]}"
        await interaction.response.edit_message(
            embed=info_embed(
                f"선택한 사이트 · **{self.values[0]}**\n\n이제 아래에서 채널을 선택해주세요.",
                title="🎯 사이트별 채널 설정",
            ),
            view=self.parent_view,
        )


class _SiteChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, parent: "SiteChannelView"):
        super().__init__(
            channel_types=[discord.ChannelType.text],
            placeholder="2️⃣ 공지를 받을 채널을 선택하세요",
            row=1,
        )
        self.parent_view = parent

    async def callback(self, interaction: discord.Interaction):
        if not self.parent_view.site_name:
            await interaction.response.send_message(
                embed=error_embed("먼저 사이트를 선택해주세요."), ephemeral=True
            )
            return

        channel = self.values[0]
        message = subscriptions_service.set_channel(
            self.parent_view.guild_id, self.parent_view.site_name, channel.id
        )
        embed = service_embed(message, title_ok="🎯 사이트별 채널을 변경했어요")
        embed.add_field(name="사이트", value=f"**{self.parent_view.site_name}**", inline=True)
        embed.add_field(name="채널", value=f"<#{channel.id}>", inline=True)
        await interaction.response.edit_message(embed=embed, view=self.parent_view)


class SiteChannelView(GuardedView):
    def __init__(self, author_id: int, guild_id: int):
        super().__init__(author_id)
        self.guild_id = guild_id
        self.site_name: str | None = None
        self.add_item(_SiteSingleSelect(self))
        self.add_item(_SiteChannelSelect(self))


# ======================= 모달 =======================


class AddEventModal(discord.ui.Modal, title="📅 구글 캘린더 일정 추가"):
    subject = discord.ui.TextInput(label="일정 제목", placeholder="예) 알고리즘 중간고사", max_length=100)
    day = discord.ui.TextInput(label="날짜 (YYYY-MM-DD)", placeholder="예) 2026-03-04", max_length=10)
    clock = discord.ui.TextInput(label="시간 (HH:MM, 24시간제)", placeholder="예) 14:30", max_length=5)

    async def on_submit(self, interaction: discord.Interaction):
        problem = validate_datetime(str(self.day), str(self.clock))
        if problem:
            await interaction.response.send_message(embed=error_embed(problem), ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        ok, message = await request_add_event(
            interaction.user.id, str(self.subject), str(self.day), str(self.clock)
        )
        embed = (
            success_embed(message, title="📅 일정을 추가했어요")
            if ok
            else error_embed(message, title="📅 일정 추가 실패")
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


class RegisterSiteModal(discord.ui.Modal, title="➕ 새 공지 사이트 등록"):
    site_name = discord.ui.TextInput(label="사이트 이름", placeholder="예) 컴인_장학공지", max_length=50)
    list_url = discord.ui.TextInput(label="공지 목록 페이지 URL", placeholder="https://...")
    detail_url = discord.ui.TextInput(label="게시글 상세 페이지 URL", placeholder="https://...")

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        ok, message = await asyncio.to_thread(
            site_registration_service.register_site,
            str(self.site_name).strip(),
            str(self.list_url).strip(),
            str(self.detail_url).strip(),
        )
        embed = (
            success_embed(message, title="➕ 사이트를 등록했어요")
            if ok
            else error_embed(message, title="➕ 사이트 등록 실패")
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        if ok:
            print(f"[사이트등록] {self.site_name} 등록 완료 (by guild {interaction.guild_id})")


# ======================= 메인 패널 =======================


class MainPanelView(GuardedView):
    def __init__(self, bot, author_id: int, *, is_admin_guild: bool):
        super().__init__(author_id)
        self.bot = bot
        if not is_admin_guild:
            self.remove_item(self.send_now)
            self.remove_item(self.register_site)

    # --- 1행: 공지/채널 설정 ---

    @discord.ui.button(label="공지 설정", emoji="🔔", style=discord.ButtonStyle.primary, row=0)
    async def subscribe(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = SubscribeView(self.author_id, interaction.guild_id)
        await interaction.response.send_message(
            embed=info_embed(
                "공지를 받을(또는 받지 않을) 사이트를 선택해주세요.\n🌐 **전체**는 서버 전체 수신 여부를 바꿉니다.",
                title="🔔 공지 수신 설정",
            ),
            view=view,
            ephemeral=True,
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="기본 채널", emoji="📺", style=discord.ButtonStyle.secondary, row=0)
    async def base_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = BaseChannelView(self.author_id, interaction.guild_id)
        await interaction.response.send_message(
            embed=info_embed("공지를 기본으로 받을 채널을 선택해주세요.", title="📺 기본 채널 변경"),
            view=view,
            ephemeral=True,
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="사이트별 채널", emoji="🎯", style=discord.ButtonStyle.secondary, row=0)
    async def site_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = SiteChannelView(self.author_id, interaction.guild_id)
        await interaction.response.send_message(
            embed=info_embed(
                "사이트를 고른 뒤, 그 사이트의 공지를 받을 채널을 선택해주세요.",
                title="🎯 사이트별 채널 설정",
            ),
            view=view,
            ephemeral=True,
        )
        view.message = await interaction.original_response()

    # --- 2행: 정보/등록/도움말 ---

    @discord.ui.button(label="내 설정 보기", emoji="📋", style=discord.ButtonStyle.primary, row=1)
    async def show_info(self, interaction: discord.Interaction, button: discord.ui.Button):
        status = guilds_service.get_status(interaction.guild_id)
        if status is None:
            await interaction.response.send_message(
                embed=error_embed("등록되지 않은 서버입니다. **🧾 서버 등록** 버튼을 먼저 눌러주세요."),
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            embed=guild_info_embed(interaction.guild, status), ephemeral=True
        )

    @discord.ui.button(label="서버 등록", emoji="🧾", style=discord.ButtonStyle.secondary, row=1)
    async def register_guild(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        channel_id = first_sendable_channel_id(guild)
        if channel_id is None:
            await interaction.response.send_message(
                embed=error_embed("메세지를 보낼 수 있는 채널을 찾지 못했습니다. 봇 권한을 확인해주세요."),
                ephemeral=True,
            )
            return

        message = guilds_service.add_guild(guild.id, channel_id)
        embed = service_embed(message, title_ok="🧾 서버 등록 완료")
        embed.add_field(name="기본 채널", value=f"<#{channel_id}>", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="도움말", emoji="📖", style=discord.ButtonStyle.secondary, row=1)
    async def show_help(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(embed=help_embed(), ephemeral=True)

    # --- 3행: 구글 연동 ---

    @discord.ui.button(label="구글 연동", emoji="🔗", style=discord.ButtonStyle.primary, row=2)
    async def google_link(self, interaction: discord.Interaction, button: discord.ui.Button):
        url = f"{settings.web_url.rstrip('/')}/oauth/google/start?user_id={interaction.user.id}"
        view = discord.ui.View(timeout=180)
        view.add_item(discord.ui.Button(label="구글 로그인 하러 가기", emoji="🔗", url=url))
        await interaction.response.send_message(
            embed=info_embed(
                "아래 버튼을 눌러 구글 로그인과 권한 동의를 완료해주세요.\n"
                "연동을 마치면 **📅 일정 추가**를 사용할 수 있어요.",
                title="🔗 구글 계정 연동",
            ),
            view=view,
            ephemeral=True,
        )

    @discord.ui.button(label="일정 추가", emoji="📅", style=discord.ButtonStyle.primary, row=2)
    async def add_event(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddEventModal())

    # --- 4행: 관리자 전용 ---

    @discord.ui.button(label="지금 발송", emoji="🚀", style=discord.ButtonStyle.danger, row=3)
    async def send_now(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.bot.send_notice()
        await interaction.followup.send(
            embed=success_embed("공지를 수동으로 발송했습니다.", title="🚀 발송 완료"), ephemeral=True
        )

    @discord.ui.button(label="사이트 등록", emoji="➕", style=discord.ButtonStyle.danger, row=3)
    async def register_site(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RegisterSiteModal())


def first_sendable_channel_id(guild: discord.Guild) -> int | None:
    me = guild.me
    if me is None:
        return None
    for channel in guild.text_channels:
        perms = channel.permissions_for(me)
        if perms.view_channel and perms.send_messages:
            return channel.id
    return None
