import discord
from discord.ext import commands, tasks
from datetime import time
import zoneinfo
from service import users_service, notices_service, subscriptions_service
from config import settings

KST = zoneinfo.ZoneInfo("Asia/Seoul")

class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        self.ids:set[int]
        super().__init__(command_prefix="!",intents = intents)

    async def setup_hook(self):
        try:
            notices_service.init_bot()
        except Exception as exc:
            print(f"DB 세팅을 실패했습니다.\n오류 메세지 : {exc}")
            return
        
        # 봇 공지 수신 여부 설정 : !공지 {site} {받기/안받기}
        @self.command(name="공지", help="공지 수신 여부를 설정합니다. ex) !공지 (사이트 이름) (받기/안받기)")
        async def set_notice(ctx:commands.Context, site_name:str, action:str):

            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            
            if not action in ("받기","안받기"):
                await ctx.send("사용법: `!공지 {site_name} {받기/안받기}`\n예: `!공지 컴인_학사공지 받기`")
                return
            
            agree = True if action=="받기" else False

            if site_name == "전체":
                await ctx.send(users_service.want_message(ctx.guild.id, agree))
                return
            elif site_name in settings.site_list:
                await ctx.send(subscriptions_service.subscribe(ctx.guild.id, site_name, agree))
                return 
            else:
                await ctx.send("올바른 사이트 명이 아닙니다. 목록 보기 -> !help")
                return 

        
        
        # 메세지 수신 희망 채널 설정.(일괄 변경) : !기본채널변경 #(채널명)
        @self.command(name="기본채널변경",help="공지를 받는 기본 채널을 변경합니다.")
        async def move_channel(ctx:commands.Context, channel:discord.TextChannel):
            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            
            await ctx.send(users_service.set_base_channel(ctx.guild.id, channel.id))
            return
        

        # 사이트 별 공지 수신 채널 설정.(개별 변경) : !개별채널변경 (사이트명) #(채널명)
        @self.command(name="개별채널변경", help="사이트 별로, 공지를 받을 채널을 설정합니다.")
        async def set_channel(ctx:commands.Context, site_name:str, channel:discord.TextChannel):
            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            msg = subscriptions_service.set_channel(ctx.guild.id, site_name, channel.id)
            await ctx.send(f"{msg}\n설정 채널: {channel.mention}")


        # 공지 수신 리스트 보기 : !사용자정보
        @self.command(name="사용자정보",help="사용자의 현재 서버 ID, 채널ID, 사이트 별 수신여부와 채널을 출력합니다.")
        async def notice_info(ctx:commands.Context):
            if ctx.guild is None:
                await ctx.send("서버에서만 사용할 수 있는 명령어입니다.")
                return
            
            await ctx.send(users_service.get_following(ctx.guild.id))
            return
        
        # 서버 입장 시 자동 등록이 제대로 안된 경우의 수동 등록 : !사용자등록
        @self.command(name="사용자등록",help="자동 등록이 되지 않은 경우, 사용자를 수동등록합니다.")
        async def registeration(ctx:commands.Context):
            channel_id = None
            guild=ctx.guild
            me = guild.me
            if me:
                for ch in guild.text_channels:
                    perms = ch.permissions_for(me)
                    if perms.view_channel and perms.send_messages:
                        channel_id = ch.id
                        break
            if channel_id is None:
                print("보낼 수 있는 채널을 찾지 못했습니다. 권한을 확인해주세요.")
                return
            msg = users_service.add_user(guild.id,channel_id)
            await ctx.send(msg)
            return 
        
        # 명령어 보기: !명령어
        @self.command(name="명령어",help="사용가능한 명령어를 표시합니다.")
        async def introduce(ctx:commands.Context):
            sites = "\n\t\t\t-".join(settings.site_list)
            msg = (
                "\n**명령어 목록**\n\n"
                "**!공지 전체 받기** / **!공지 전체 안받기**  \n\t\t\t-->  공지 수신 전체를 거부합니다.\n"
                "**!공지 (사이트명) 받기** / **!공지 (사이트명) 안받기** \n\t\t\t--> 특정 사이트의 공지 수신을 거부합니다.\n"
                f"** 사이트 목록 ** : \n```\n\t\t\t-{sites}```\n"
                "**!기본채널변경 #(채널명)** \n\t\t\t-->  공지를 전달받는 기본 채널을 변경합니다.\n"
                "**!개별채널변경 사이트명 #(채널명)** \n\t\t\t--> 사이트 별 공지를 전달받는 채널을 변경합니다.\n"
                "**!사용자정보** \n\t\t\t--> 사용자의 현재 서버 ID, 채널ID, 사이트 별 수신여부와 채널을 출력합니다.\n"
                "**!사용자등록** \n\t\t\t--> 서버 입장 시 진행되는 자동 등록에 오류가 발생한 경우, 이를 수동으로 진행합니다.\n"
                )
            await ctx.send(msg)
            return

        self.run_jobs.start()

    @tasks.loop(time=[
            time(9, 0, tzinfo=KST),
            time(12, 0, tzinfo=KST),
            time(15, 0, tzinfo=KST),
            time(18, 0, tzinfo=KST),
        ])
    async def run_jobs(self):
            await self.send_notice()

    @run_jobs.before_loop
    async def before_run_jobs(self):
            await self.wait_until_ready()
    
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\n노티스봇 가동!")
        self.ids={g.id for g in self.guilds}
    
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
        if channel_id is None:
            print("보낼 수 있는 채널을 찾지 못했습니다. 권한을 확인해주세요.")
            return
        users_service.add_user(guild.id,channel_id)
        print(f"서버(id:{guild.id})에 입장합니다.\n기본 채널id:{channel_id}")
        channel = self.get_channel(channel_id) 
        if channel is None: 
            channel = await self.fetch_channel(channel_id)
        msg = (
            "안녕하세요! 충남대 컴퓨터인공지능학부 공지봇 입니다.\n"
            "매일 9시,12시,15시,18시에 알림을 확인해 메세지를 보내드립니다.\n"
            "'!명령어'를 통해 명령어를 확인하실 수 있습니다."
        )
        await channel.send(msg)


    async def on_guild_remove(self, guild:discord.Guild):
        users_service.erase_user(guild.id)


    def run(self):
        token = settings.discord_bot_token
        return super().run(token)

    # 공지 기능. 매일 일정 시간마다 작동해야함.
    async def send_notice(self):

        try:
            print("크롤링을 시작합니다...")
            count = 0
            for site_name in settings.site_list:
                
                print(f"{count+1}번째 사이트의 크롤링 중입니다... (완료된 사이트: {count} 개)")
                
                messages = notices_service.get_message(site_name)
                if messages:
                    print(f"{len(messages)} 개의 공지사항을 불러왔습니다!")
                    for channel_id in users_service.get_followers(site_name):
                        try:
                            if channel_id is None: continue
                            channel = self.get_channel(channel_id) 
                            if channel is None: 
                                channel = await self.fetch_channel(channel_id)
                            for message in messages:
                                text = message[0]
                                files= notices_service.byte_to_image(message[1])
                                if len(message[1])==0:
                                    await channel.send(text)
                                elif len(message[1])==1:
                                    await channel.send(text,file=files)
                                else:
                                    await channel.send(text,files=files)

                        except discord.Forbidden:
                            print(f"[권한없음] channel_id={channel_id}")
                        except discord.NotFound:
                            print(f"[채널없음] channel_id={channel_id}")
                        except discord.HTTPException as e:
                            print(f"[전송실패] channel_id={channel_id} err={e}")
                count+=1
        
        except Exception as exc:
            print(f"예외 발생!! 사유 : {exc}")

        finally:
            print("새로운 공지의 발송이 완료되었습니다!")
