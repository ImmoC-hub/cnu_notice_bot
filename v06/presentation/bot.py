import discord
from discord.ext import commands

from service import starter, messenger

from models import Setting, Site

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self,setting:Setting,sites:dict[Site]):
        intents = discord.Intents.default()
        self.setting=setting
        self.sites=sites
        super().__init__(intents = intents)

    async def setup_hook(self):
        starter.start(self.setting)
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\nid = {self.user.id}")

        for site in self.sites:
            channel = self.get_channel(site.channel_id)
            await channel.send(messenger.message(site))