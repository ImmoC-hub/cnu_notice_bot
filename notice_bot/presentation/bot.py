import discord
from discord.ext import commands

from service import messenger, users_manager
from config import site_list
from models import Setting, Site, Users

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self,settings:Setting,sites:list[Site]):
        intents = discord.Intents.default()
        self.settings=settings
        self.sites=sites
        self.ids:set[int]
        super().__init__(command_prefix="!",intents = intents)

    async def setup_hook(self):
        try:
            messenger.init_bot(self.settings)
        except Exception as exc:
            print(f"DB 세팅을 실패했습니다.\n오류 메세지 : {exc}")
            return
        
        # 봇 공지 수신 여부 설정 : !공지 {site} {받기/안받기}
        @self.command(name="공지", help="공지 수신 여부를 설정합니다. ex) !공지 (사이트) (받기/안받기)")
        async def set_notice(ctx:commands.Context, site:str, action:str):

            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            
            if not action in ("받기","안받기"):
                await ctx.send("사용법: `!공지 {site} {받기/안받기}`\n예: `!공지 컴인_학사공지 받기`")
                return
            
            agree = True if action=="받기" else False

            if site == "전체":
                await ctx.send(users_manager.want_message(ctx.guild.id, agree))
                return
            elif site in site_list:
                await ctx.send("올바른 사이트 명이 아닙니다. 목록 보기 -> !help")
                return 
            else:
                await ctx.send("올바른 사이트 명이 아닙니다. 목록 보기 -> !help")
                return 

        
        
        # 메세지 수신 희망 채널 설정.(일괄 변경) : !공지 채널 {channel_id} 
        @self.command(name="공지채널",help="공지를 임의의 채널에서 받도록 합니다.")
        async def move_channel(ctx:commands.Context, channel:discord.TextChannel):
            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            
            await ctx.send(users_manager.set_channel(ctx.guild.id, channel.id))
            return
            

        # 공지 수신 리스트 보기 : !공지 정보
        @self.command(name="공지정보",help="공지 수신과 관련된 정보를 표시합니다.(채널, 사이트 등)")
        async def notice_info(ctx:commands.Context):
            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            
            await ctx.send(users_manager.get_following(ctx.guild.id))
            return

    
    async def on_ready(self):
        print(f"Logged in as {self.user}\n노티스봇 가동!")
        self.ids={g.id for g in self.guilds}
        self.loop.create_task(self.run_job_and_exit())
    
    async def on_guild_join(self, guild:discord.Guild):
        # 봇이 메시지 보낼 수 있는 첫 텍스트 채널 찾기
        channel_id = None
        me = guild.me
        if me:
            for ch in guild.text_channels:
                perms = ch.permissions_for(me)
                if perms.view_channel and perms.send_messages:
                    channel_id = ch.id
                    break
        users_manager.add_user(guild.id,channel_id)

    async def on_guild_remove(self, guild:discord.Guild):
        users_manager.erase_user(guild.id)


    def run(self):
        token = self.settings.discord_bot_token
        return super().run(token)


    async def run_job_and_exit(self):

        try:
            print("크롤링을 시작합니다...")
            count = 0
            for site in self.sites:
                
                print(f"{count+1}번째 사이트의 크롤링 중입니다... (완료된 사이트: {count} 개)")
                
                messages = messenger.message(site)
                if messages:
                    print(f"{len(messages)} 개의 공지사항을 불러왔습니다!")
                    for channel_id in users_manager.get_follower(site.site):
                        channel = self.get_channel(channel_id) 
                        if channel is None: 
                            channel = await self.fetch_channel(channel_id)
                        await channel.send(messages)
                count+=1

        except Exception as exc:
            print(f"예외 발생!! 사유 : {exc}")

        finally:
            print("새로운 공지의 발송이 완료되었습니다!")
            await self.close()
