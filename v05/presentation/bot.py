import discord
from discord.ext import commands

from v05.config import settings_com
from v05.presentation.ui import MainView

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents = intents)

    async def setup_hook(self):
        # (선택) 길드 전용 sync
        if settings_com.guild_id:
            guild = discord.Object(id=settings_com.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\nid = {self.user.id}")


        channel = self.get_channel(settings_com.channel_id)
        if channel is None:
            channel = await self.fetch_channel(settings_com.channel_id)

        view=MainView()
        await channel.send(
            content="📌 **CNU 학사공지 봇 패널** (10분 후 만료)\n원하는 버튼을 눌러주세요.",
            view=view
            )
