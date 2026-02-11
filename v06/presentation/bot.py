import discord
from discord.ext import commands

from service import messenger

from models import Setting, Site

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self,settings:Setting,sites:list[Site]):
        intents = discord.Intents.default()
        self.settings=settings
        self.sites=sites
        super().__init__(intents = intents)

    async def setup_hook(self):
        messenger.init_bot(self.settings)
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\nid = {self.user.id}")
    
    async def run(self):
        token = self.settings.discord_bot_token
        return super().run(token)


    async def run_job_and_exit(self):

        try:

            for site in self.sites:

                channel = self.get_channel(site.channel_id)
                messages = messenger.message(self.settings.headers,site)
                
                for message in messages:
                    await channel.send(message)

        except Exception as exc:
            print("!예외 발생"+exc)

        finally:
            await self.close()
