import discord
from discord.ext import commands

from service import messenger

from models import Setting, Site

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self,settings:Setting,sites:list[Site]):
        intents = discord.Intents.default()
        self.settings=settings
        self.sites=sites
        super().__init__(command_prefix="!",intents = intents)

    async def setup_hook(self):
        messenger.init_bot(self.settings)
        print("DB 세팅을 완료했습니다.")
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\n노티스봇 가동!")
        self.loop.create_task(self.run_job_and_exit())
    
    def run(self):
        token = self.settings.discord_bot_token
        return super().run(token)


    async def run_job_and_exit(self):

        try:
            print("크롤링을 시작합니다...")
            count = 0
            for site in self.sites:
                
                print(f"{count+1}번째 사이트의 크롤링 중입니다... (완료된 사이트: {count} 개)")
                channel = self.get_channel(site.channel_id)
                if channel is None:
                    channel = await self.fetch_channel(site.channel_id)
                if channel:
                    print("채널이 연결되었습니다.")
                else:
                    print("채널 연결에 실패했습니다.")
                messages = messenger.message(site)
                if messages:
                    print(f"{len(messages)} 개의 공지사항을 불러왔습니다!")
                else:
                    print("새로운 공지가 없습니다.")
                
                print("메세지를 발송합니다...")
                for message in messages:
                    await channel.send(message)
                print("메세지 발송 완료.")

                count+=1

        except Exception as exc:
            print(f"예외 발생!! 사유 : {exc}")

        finally:
            print("모든 새 공지를 발송했습니다!")
            await self.close()
