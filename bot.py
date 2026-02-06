import discord
from discord.ext import commands

from cnu_bot.config import load_settings
from cnu_bot.infra.db import create_engine_and_session, init_db
from cnu_bot.ui.views import PanelView, NoticeListView
from cnu_bot.crawler.cnu_notice import fetch_page1_list, NoticeItem
from cnu_bot.services.sync_service import sync_page1_notices
from cnu_bot.infra.models import Notice, ImportantNotice
from sqlalchemy import select, delete


class CnuNoticeBot(commands.Bot):
    def __init__(self, *, settings, SessionLocal):
        intents = discord.Intents.default()  # privileged intents 미사용
        super().__init__(command_prefix="!", intents=intents)
        self.settings = settings
        self.SessionLocal = SessionLocal

    async def setup_hook(self) -> None:
        # (선택) 길드 전용 sync
        if self.settings.guild_id:
            guild = discord.Object(id=self.settings.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self):
        print(f"Logged in as {self.user} (id={self.user.id})")


def main():
    settings = load_settings()
    engine, SessionLocal = create_engine_and_session(settings.db_path)
    init_db(engine)

    bot = CnuNoticeBot(settings=settings, SessionLocal=SessionLocal)

    # ---- Slash Commands ----

    @bot.tree.command(name="panel", description="공지 확인/목록/DB 기능 패널을 표시합니다.")
    async def panel(interaction: discord.Interaction):
        view = PanelView(settings.list_url, SessionLocal)
        await interaction.response.send_message(
            "📌 **CNU 학사공지 봇 패널** (10분 후 만료)\n원하는 버튼을 눌러주세요.",
            view=view
        )

    @bot.tree.command(name="sync", description="1페이지 공지와 DB를 동기화하고 새 공지를 보여줍니다.")
    async def sync(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        result = sync_page1_notices(settings.list_url, SessionLocal)

        msg = f"✅ 동기화 완료: 새 공지 {len(result.added)}개 추가 / {result.removed_count}개 삭제 (현재 1페이지 총 {result.total_now}개)"
        if not result.added:
            await interaction.followup.send(msg)
            return

        view = NoticeListView(result.added, SessionLocal, title="새 공지 목록", list_url=settings.list_url)
        await interaction.followup.send(content=msg + "\n\n**새 공지 목록**", view=view)

    @bot.tree.command(name="page1", description="현재 1페이지 공지 목록을 가져와 버튼으로 보여줍니다.")
    async def page1(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        items = fetch_page1_list(settings.list_url)
        items.sort(key=lambda x: x.date_iso, reverse=True)
        view = NoticeListView(items, SessionLocal, title="현재 1페이지 공지 목록", list_url=settings.list_url)
        await interaction.followup.send(content=f"**현재 1페이지 공지 목록** (총 {len(items)}개)", view=view)

    @bot.tree.command(name="saved", description="DB에 저장된(현재 1페이지 기준) 공지 목록을 보여줍니다.")
    async def saved(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        with SessionLocal() as db:
            rows = db.scalars(select(Notice).order_by(Notice.date.desc())).all()
        items = [NoticeItem(url=r.url, title=r.title, date_iso=r.date) for r in rows]
        view = NoticeListView(items, SessionLocal, title="DB 저장 공지 목록(1페이지)", list_url=settings.list_url)
        await interaction.followup.send(content=f"**DB 저장 공지 목록(1페이지)** (총 {len(items)}개)", view=view)

    @bot.tree.command(name="scrapped", description="스크랩(중요 공지) 목록을 보여줍니다.")
    async def scrapped(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        with SessionLocal() as db:
            rows = db.scalars(select(ImportantNotice).order_by(ImportantNotice.date.desc())).all()
        items = [NoticeItem(url=r.url, title=r.title, date_iso=r.date) for r in rows]
        view = NoticeListView(items, SessionLocal, title="스크랩(중요 공지) 목록", list_url=settings.list_url)
        await interaction.followup.send(content=f"**스크랩(중요 공지) 목록** (총 {len(items)}개)", view=view)

    @bot.tree.command(name="reset_db", description="DB를 초기화합니다(Notice/Important 모두 삭제).")
    async def reset_db(interaction: discord.Interaction):
        # 안전을 위해 확인 2단계는 Panel에서 제공하지만,
        # 커맨드는 즉시 실행(가정: 명령 실행자는 의도를 확실히 가짐)
        await interaction.response.defer(thinking=True)
        with SessionLocal() as db:
            db.execute(delete(Notice))
            db.execute(delete(ImportantNotice))
            db.commit()
        await interaction.followup.send("🧹 DB를 초기화했습니다.")

    bot.run(settings.discord_token)


if __name__ == "__main__":
    main()
