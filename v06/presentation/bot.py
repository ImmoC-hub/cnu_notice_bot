import discord
from discord.ext import commands

from service import messenger

from models import Setting, Site

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self,setting:Setting,sites:dict[Site]):
        intents = discord.Intents.default()
        self.setting=setting
        self.sites=sites
        super().__init__(intents = intents)

    async def setup_hook(self):
        messenger.init_bot(self.setting)
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\nid = {self.user.id}")
    
    async def run_job_and_exit(self):

        try:

            for site in self.sites:

                channel = self.get_channel(site.channel_id)
                messages = messenger.message(self.setting.headers,site)
                
                for message in messages:
                    await channel.send(message)

        except Exception as exc:
            print("!예외 발생"+exc.msg)

        finally:
            await self.close()
