import discord
from sqlalchemy import select, delete

from cnu_bot.crawler.cnu_notice import fetch_page1_list, fetch_notice_detail, NoticeItem
from cnu_bot.infra.models import Notice, ImportantNotice
from cnu_bot.utils.text import split_discord_messages, iso_to_yyyy_mm_dd_dots


MAX_COMPONENTS = 25
VIEW_TIMEOUT_SEC = 600  # 10분


def truncate_label(s: str, max_len: int = 80) -> str:
    s = s.strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


class NoticeButton(discord.ui.Button):
    def __init__(
        self,
        item: NoticeItem,
        SessionLocal,
        *,
        list_url: str | None = None,
        return_items: list[NoticeItem] | None = None,
        return_title: str | None = None,
        return_page: int | None = None,
        return_per_page: int | None = None,
    ):
        super().__init__(
            style=discord.ButtonStyle.primary,
            label=truncate_label(item.title),
        )
        self.item = item
        self.SessionLocal = SessionLocal
        self.list_url = list_url
        self.return_items = return_items
        self.return_title = return_title
        self.return_page = return_page
        self.return_per_page = return_per_page

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)

        detail = fetch_notice_detail(self.item.url)

        # DB에 content 업데이트(Notice/Important 모두)
        with self.SessionLocal() as db:
            n = db.get(Notice, self.item.url)
            if n:
                n.title = self.item.title
                n.date = self.item.date_iso
                n.content = detail.content_text

            imp = db.get(ImportantNotice, self.item.url)
            if imp:
                imp.title = self.item.title
                imp.date = self.item.date_iso
                imp.content = detail.content_text
            db.commit()

        header = (
            f"**공지 제목**: {detail.title}\n"
            f"**등록일**: {iso_to_yyyy_mm_dd_dots(detail.date_iso)}\n"
            f"**URL**: {detail.url}\n\n"
        )
        body = detail.content_text
        full = header + body

        parts = split_discord_messages(full, limit=2000)
        for i, p in enumerate(parts):
            if i == 0:
                await interaction.followup.send(
                    p,
                    view=NoticeDetailView(
                        self.item,
                        self.SessionLocal,
                        list_url=self.list_url,
                        return_items=self.return_items,
                        return_title=self.return_title,
                        return_page=self.return_page,
                        return_per_page=self.return_per_page,
                    ),
                )
            else:
                await interaction.followup.send(p)


class NoticeDetailView(discord.ui.View):
    def __init__(
        self,
        item: NoticeItem,
        SessionLocal,
        *,
        list_url: str | None = None,
        return_items: list[NoticeItem] | None = None,
        return_title: str | None = None,
        return_page: int | None = None,
        return_per_page: int | None = None,
    ):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)
        self.item = item
        self.SessionLocal = SessionLocal
        self.list_url = list_url
        self.return_items = return_items
        self.return_title = return_title
        self.return_page = return_page
        self.return_per_page = return_per_page

        # 버튼 라벨/스타일은 현재 스크랩 상태에 따라 설정
        with self.SessionLocal() as db:
            is_scrapped = db.get(ImportantNotice, item.url) is not None

        self.add_item(ScrapToggleButton(item, SessionLocal, is_scrapped))

        if self.return_items is not None and self.return_title is not None:
            self.add_item(BackToListButton(
                list_url=self.list_url,
                items=self.return_items,
                title=self.return_title,
                page=self.return_page or 0,
                per_page=self.return_per_page or 23,
                SessionLocal=self.SessionLocal,
            ))

        if self.list_url:
            self.add_item(BackToMenuButton(self.list_url, self.SessionLocal))


class BackToListButton(discord.ui.Button):
    def __init__(self, *, list_url: str | None, items: list[NoticeItem], title: str, page: int, per_page: int, SessionLocal):
        super().__init__(style=discord.ButtonStyle.secondary, label="목록으로")
        self.list_url = list_url
        self.items = items
        self.title = title
        self.page = page
        self.per_page = per_page
        self.SessionLocal = SessionLocal

    async def callback(self, interaction: discord.Interaction):
        view = NoticeListView(
            self.items,
            self.SessionLocal,
            title=self.title,
            list_url=self.list_url,
            initial_page=self.page,
            per_page=self.per_page,
        )
        total_pages = max(1, (len(self.items) + view.per_page - 1) // view.per_page)
        content = f"**{self.title}** (페이지 {view.page + 1}/{total_pages}, 총 {len(self.items)}개)"
        await interaction.response.edit_message(content=content, view=view)


class BackToMenuButton(discord.ui.Button):
    def __init__(self, list_url: str, SessionLocal):
        super().__init__(style=discord.ButtonStyle.secondary, label="메뉴로")
        self.list_url = list_url
        self.SessionLocal = SessionLocal

    async def callback(self, interaction: discord.Interaction):
        view = PanelView(self.list_url, self.SessionLocal)
        await interaction.response.edit_message(
            content="📌 **CNU 학사공지 봇 패널** (10분 후 만료)\n원하는 버튼을 눌러주세요.",
            view=view,
        )


class ScrapToggleButton(discord.ui.Button):
    def __init__(self, item: NoticeItem, SessionLocal, is_scrapped: bool):
        super().__init__(
            style=discord.ButtonStyle.success if not is_scrapped else discord.ButtonStyle.danger,
            label="스크랩" if not is_scrapped else "스크랩 해제",
        )
        self.item = item
        self.SessionLocal = SessionLocal
        self.is_scrapped = is_scrapped

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)

        with self.SessionLocal() as db:
            if self.is_scrapped:
                db.execute(delete(ImportantNotice).where(ImportantNotice.url == self.item.url))
                db.commit()
                await interaction.followup.send("✅ 스크랩을 해제했습니다.")
            else:
                # 내용이 DB에 없다면 상세 크롤링해서 저장(요구사항: 스크랩 시 중요공지에 저장)
                detail = fetch_notice_detail(self.item.url)

                db.merge(ImportantNotice(
                    url=self.item.url,
                    title=self.item.title,
                    date=self.item.date_iso,
                    content=detail.content_text,
                ))
                db.commit()
                await interaction.followup.send("✅ 스크랩에 저장했습니다.")


class NoticeListView(discord.ui.View):
    """
    공지 목록(버튼) + 페이지네이션(이전/다음)
    - 버튼 25개 제한 때문에, 페이지당 버튼 수를 보수적으로 23개로 설정(이전/다음 2개 확보)
    """
    def __init__(
        self,
        items: list[NoticeItem],
        SessionLocal,
        title: str,
        *,
        list_url: str | None = None,
        initial_page: int = 0,
        per_page: int = 23,
    ):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)
        self.items = items
        self.SessionLocal = SessionLocal
        self.page = max(0, initial_page)
        self.title = title
        self.list_url = list_url

        self.per_page = per_page
        self._render()

    def _render(self):
        self.clear_items()

        start = self.page * self.per_page
        end = start + self.per_page
        page_items = self.items[start:end]

        for item in page_items:
            self.add_item(NoticeButton(
                item,
                self.SessionLocal,
                list_url=self.list_url,
                return_items=self.items,
                return_title=self.title,
                return_page=self.page,
                return_per_page=self.per_page,
            ))

        # 페이지네이션 버튼
        total_pages = max(1, (len(self.items) + self.per_page - 1) // self.per_page)

        prev_disabled = (self.page <= 0)
        next_disabled = (self.page >= total_pages - 1)

        self.add_item(PageNavButton(label="이전", direction=-1, disabled=prev_disabled))
        self.add_item(PageNavButton(label="다음", direction=+1, disabled=next_disabled))

    async def update_message(self, interaction: discord.Interaction):
        total_pages = max(1, (len(self.items) + self.per_page - 1) // self.per_page)
        content = f"**{self.title}** (페이지 {self.page + 1}/{total_pages}, 총 {len(self.items)}개)"
        self._render()
        await interaction.response.edit_message(content=content, view=self)


class PageNavButton(discord.ui.Button):
    def __init__(self, label: str, direction: int, disabled: bool):
        super().__init__(style=discord.ButtonStyle.secondary, label=label, disabled=disabled)
        self.direction = direction

    async def callback(self, interaction: discord.Interaction):
        view = self.view
        if not isinstance(view, NoticeListView):
            return
        view.page = max(0, view.page + self.direction)
        await view.update_message(interaction)


class ResetConfirmView(discord.ui.View):
    def __init__(self, SessionLocal):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)
        self.SessionLocal = SessionLocal

    @discord.ui.button(label="정말 초기화", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(thinking=True)
        with self.SessionLocal() as db:
            db.execute(delete(Notice))
            db.execute(delete(ImportantNotice))
            db.commit()
        await interaction.followup.send("🧹 DB를 초기화했습니다.")

    @discord.ui.button(label="취소", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="취소했습니다.", view=None)


class PanelView(discord.ui.View):
    def __init__(self, list_url: str, SessionLocal):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)
        self.list_url = list_url
        self.SessionLocal = SessionLocal

    @discord.ui.button(label="공지 확인", style=discord.ButtonStyle.primary)
    async def sync(self, interaction: discord.Interaction, button: discord.ui.Button):
        from cnu_bot.services.sync_service import sync_page1_notices

        await interaction.response.defer(thinking=True)
        result = sync_page1_notices(self.list_url, self.SessionLocal)

        msg = f"✅ 동기화 완료: 새 공지 {len(result.added)}개 추가 / {result.removed_count}개 삭제 (현재 1페이지 총 {result.total_now}개)"
        if not result.added:
            await interaction.followup.send(msg)
            return

        view = NoticeListView(result.added, self.SessionLocal, title="새 공지 목록", list_url=self.list_url)
        await interaction.followup.send(content=msg + "\n\n**새 공지 목록**", view=view)

    @discord.ui.button(label="현재 1페이지 목록", style=discord.ButtonStyle.secondary)
    async def page1(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(thinking=True)
        items = fetch_page1_list(self.list_url)
        items.sort(key=lambda x: x.date_iso, reverse=True)
        view = NoticeListView(items, self.SessionLocal, title="현재 1페이지 공지 목록", list_url=self.list_url)
        await interaction.followup.send(content=f"**현재 1페이지 공지 목록** (총 {len(items)}개)", view=view)

    @discord.ui.button(label="DB 저장 목록", style=discord.ButtonStyle.secondary)
    async def saved(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(thinking=True)
        with self.SessionLocal() as db:
            rows = db.scalars(select(Notice).order_by(Notice.date.desc())).all()
        items = [NoticeItem(url=r.url, title=r.title, date_iso=r.date) for r in rows]
        view = NoticeListView(items, self.SessionLocal, title="DB 저장 공지 목록(1페이지)", list_url=self.list_url)
        await interaction.followup.send(content=f"**DB 저장 공지 목록(1페이지)** (총 {len(items)}개)", view=view)

    @discord.ui.button(label="스크랩 목록", style=discord.ButtonStyle.success)
    async def scrapped(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(thinking=True)
        with self.SessionLocal() as db:
            rows = db.scalars(select(ImportantNotice).order_by(ImportantNotice.date.desc())).all()
        items = [NoticeItem(url=r.url, title=r.title, date_iso=r.date) for r in rows]
        view = NoticeListView(items, self.SessionLocal, title="스크랩(중요 공지) 목록", list_url=self.list_url)
        await interaction.followup.send(content=f"**스크랩(중요 공지) 목록** (총 {len(items)}개)", view=view)

    @discord.ui.button(label="DB 초기화", style=discord.ButtonStyle.danger)
    async def reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="⚠️ 정말 DB를 초기화하시겠습니까?", view=ResetConfirmView(self.SessionLocal))
