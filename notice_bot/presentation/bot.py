from __future__ import annotations

import discord
import zoneinfo
import asyncio
import time as pytime
from discord.ext import commands, tasks
from discord import app_commands
from datetime import time

from service import guilds_service
from service import notices_service, subscriptions_service, site_registration_service
from presentation import ui
from config import settings

KST = zoneinfo.ZoneInfo("Asia/Seoul")


class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # 슬래시만 쓸거면 없어도 되지만, 기존 프리픽스 에러처리 남겨두려면 OK
        super().__init__(command_prefix="!", intents=intents)

        self.ids: set[int] = set()

    async def setup_hook(self):
        
        print("setup_hook 실행됨...")

        # 1) 유틸 함수들 (setup_hook 내부에서 커맨드 핸들러가 쓸 수 있게 클로저로 둠)
        # 임베드(꾸민 메세지) 전송 헬퍼
        async def _send_embed(
            interaction: discord.Interaction,
            embed: discord.Embed,
            *,
            ephemeral: bool = False,
            view: discord.ui.View | None = None,
        ):
            kwargs = {"embed": embed, "ephemeral": ephemeral}
            if view is not None:
                kwargs["view"] = view

            if interaction.response.is_done():
                await interaction.followup.send(**kwargs)
            else:
                await interaction.response.send_message(**kwargs)

        # 버튼 패널 열기 (/메뉴, /패널 공용)
        async def _open_panel(interaction: discord.Interaction):
            status = guilds_service.get_status(interaction.guild_id)
            view = ui.MainPanelView(
                self,
                interaction.user.id,
                is_admin_guild=(interaction.guild_id == settings.test_guild_id),
            )
            await interaction.response.send_message(
                embed=ui.panel_embed(interaction.guild, status),
                view=view,
                ephemeral=True,
            )
            view.message = await interaction.original_response()

        # 사용자가 슬래시 명령을 보낼 때마다 콘솔에 표시
        async def _log_command(interaction: discord.Interaction) -> bool:
            # 로그를 남기다 실패하더라도 명령 자체는 막지 않는다.
            # (interaction_check에서 예외가 나면 명령이 아예 실행되지 않음)
            try:
                cmd_name = interaction.command.name if interaction.command else "unknown"
                # Namespace.__getattr__는 없는 속성에 None을 돌려주기 때문에
                # dict(namespace)를 쓰면 keys가 None으로 잡혀 TypeError가 난다.
                ns = interaction.namespace
                params = {k: v for k, v in ns} if ns is not None else {}
                print(
                    f"[명령어 수신] /{cmd_name} params={params} "
                    f"user={interaction.user} (id={interaction.user.id}) "
                    f"guild_id={interaction.guild_id}"
                )
            except Exception as exc:
                print(f"[명령어 수신] 로그 출력 실패: {exc}")
            return True

        self.tree.interaction_check = _log_command

        async def site_autocomplete(interaction: discord.Interaction, current: str):
            candidates = ["전체"] + list(settings.site_list)
            cur = (current or "").lower()
            matched = [s for s in candidates if cur in s.lower()]
            return [app_commands.Choice(name=s, value=s) for s in matched[:25]]

        # 2) /메뉴, /패널 : 버튼 GUI
        @self.tree.command(name="메뉴", description="버튼으로 모든 기능을 사용합니다.")
        @app_commands.guild_only()
        async def menu_cmd(interaction: discord.Interaction):
            await _open_panel(interaction)

        @self.tree.command(name="패널", description="버튼으로 모든 기능을 사용합니다. (/메뉴와 동일)")
        @app_commands.guild_only()
        async def panel_cmd(interaction: discord.Interaction):
            await _open_panel(interaction)

        # 3) /공지
        @self.tree.command(name="공지", description="공지 수신 여부를 설정합니다.")
        @app_commands.describe(site_name="사이트 이름(또는 전체)", action="받기/안받기")
        @app_commands.choices(action=[
            app_commands.Choice(name="받기", value="받기"),
            app_commands.Choice(name="안받기", value="안받기"),
        ])
        @app_commands.guild_only()
        async def notice_cmd(
            interaction: discord.Interaction,
            site_name: str,
            action: app_commands.Choice[str],
        ):
            agree = (action.value == "받기")

            title_ok = "🔔 공지를 받도록 설정했어요" if agree else "🔕 공지를 받지 않도록 설정했어요"

            if site_name == "전체":
                msg = guilds_service.want_message(interaction.guild_id, agree)
                await _send_embed(interaction, ui.service_embed(f"🌐 **전체** · {msg}", title_ok))
                return

            if site_name in settings.site_list:
                msg = subscriptions_service.subscribe(interaction.guild_id, site_name, agree)
                await _send_embed(interaction, ui.service_embed(f"📄 **{site_name}** · {msg}", title_ok))
                return

            await _send_embed(
                interaction,
                ui.error_embed("올바른 사이트 명이 아닙니다. `/메뉴`에서 버튼으로 선택하거나 `/명령어`에서 목록을 확인해주세요."),
                ephemeral=True,
            )

        @notice_cmd.autocomplete("site_name")
        async def notice_site_autocomplete(interaction: discord.Interaction, current: str):
            return await site_autocomplete(interaction, current)

        # 4) /기본채널변경
        @self.tree.command(name="기본채널변경", description="공지를 받는 기본 채널을 변경합니다.")
        @app_commands.describe(channel="기본으로 공지를 받을 채널")
        @app_commands.guild_only()
        async def base_channel_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
            msg = guilds_service.set_base_channel(interaction.guild_id, channel.id)
            embed = ui.service_embed(msg, title_ok="📺 기본 채널을 변경했어요")
            embed.add_field(name="설정된 채널", value=channel.mention, inline=False)
            await _send_embed(interaction, embed)

        # 5) /개별채널변경
        @self.tree.command(name="개별채널변경", description="사이트 별로 공지를 받을 채널을 설정합니다.")
        @app_commands.describe(site_name="사이트 이름", channel="해당 사이트 공지를 받을 채널")
        @app_commands.guild_only()
        async def site_channel_cmd(interaction: discord.Interaction, site_name: str, channel: discord.TextChannel):
            if site_name not in settings.site_list:
                await _send_embed(
                    interaction,
                    ui.error_embed("올바른 사이트 명이 아닙니다. `/메뉴`에서 버튼으로 선택하거나 `/명령어`에서 목록을 확인해주세요."),
                    ephemeral=True,
                )
                return

            msg = subscriptions_service.set_channel(interaction.guild_id, site_name, channel.id)
            embed = ui.service_embed(msg, title_ok="🎯 사이트별 채널을 변경했어요")
            embed.add_field(name="사이트", value=f"**{site_name}**", inline=True)
            embed.add_field(name="채널", value=channel.mention, inline=True)
            await _send_embed(interaction, embed)

        @site_channel_cmd.autocomplete("site_name")
        async def site_channel_site_autocomplete(interaction: discord.Interaction, current: str):
            return await site_autocomplete(interaction, current)

        # 6) /사용자정보
        @self.tree.command(name="사용자정보", description="서버 ID, 채널ID, 사이트 별 수신 여부와 채널을 출력합니다.")
        @app_commands.guild_only()
        async def guild_info_cmd(interaction: discord.Interaction):
            status = guilds_service.get_status(interaction.guild_id)
            if status is None:
                await _send_embed(
                    interaction,
                    ui.error_embed("등록되지 않은 서버입니다. `/사용자등록` 또는 `/메뉴`의 **🧾 서버 등록**을 먼저 눌러주세요."),
                    ephemeral=True,
                )
                return

            await _send_embed(
                interaction, ui.guild_info_embed(interaction.guild, status), ephemeral=True
            )

        # 7) /사용자등록
        @self.tree.command(name="사용자등록", description="자동 등록이 안 된 경우 수동 등록합니다.")
        @app_commands.guild_only()
        async def register_cmd(interaction: discord.Interaction):
            guild = interaction.guild
            channel_id = ui.first_sendable_channel_id(guild)

            if channel_id is None:
                await _send_embed(
                    interaction,
                    ui.error_embed("메세지를 보낼 수 있는 채널을 찾지 못했습니다. 봇 권한을 확인해주세요."),
                    ephemeral=True,
                )
                return

            msg = guilds_service.add_guild(guild.id, channel_id)
            embed = ui.service_embed(msg, title_ok="🧾 서버 등록 완료")
            embed.add_field(name="기본 채널", value=f"<#{channel_id}>", inline=False)
            await _send_embed(interaction, embed)

        # 8) /공지발송
        @self.tree.command(name="공지발송", description="공지를 수동으로 발송합니다. (테스트 서버 전용)")
        @app_commands.guild_only()
        async def manual_notice_cmd(interaction: discord.Interaction):
            if interaction.guild_id != settings.test_guild_id:
                await _send_embed(interaction, ui.error_embed("관리자 권한이 없습니다."), ephemeral=True)
                return

            await interaction.response.defer(thinking=True)
            await self.send_notice()
            await interaction.followup.send(
                embed=ui.success_embed("공지를 수동으로 발송했습니다.", title="🚀 발송 완료")
            )

        # 8-1) /사이트등록
        @self.tree.command(name="사이트등록", description="새 공지 사이트를 자동으로 등록합니다. (테스트 서버 전용)")
        @app_commands.describe(
            site_name="새로 등록할 사이트 이름",
            list_url="공지 목록 페이지 URL",
            detail_url="목록의 게시글 하나를 열었을 때 나오는 상세 페이지 URL",
        )
        @app_commands.guild_only()
        async def register_site_cmd(
            interaction: discord.Interaction,
            site_name: str,
            list_url: str,
            detail_url: str,
        ):
            if interaction.guild_id != settings.test_guild_id:
                await _send_embed(interaction, ui.error_embed("관리자 권한이 없습니다."), ephemeral=True)
                return

            await interaction.response.defer(thinking=True)
            ok, msg = await asyncio.to_thread(
                site_registration_service.register_site, site_name, list_url, detail_url
            )
            await interaction.followup.send(
                embed=(
                    ui.success_embed(msg, title="➕ 사이트를 등록했어요")
                    if ok
                    else ui.error_embed(msg, title="➕ 사이트 등록 실패")
                )
            )
            if ok:
                print(f"[사이트등록] {site_name} 등록 완료 (by guild {interaction.guild_id})")

        # 9) /명령어
        @self.tree.command(name="명령어", description="사용 가능한 명령어를 표시합니다.")
        async def help_cmd(interaction: discord.Interaction):
            await _send_embed(interaction, ui.help_embed(), ephemeral=True)

        # 10) 구글 연동
        @self.tree.command(name="구글연동",description="구글 계정을 연동합니다.")
        async def google_oauth(interaction:discord.Interaction):
            url = f"{settings.web_url.rstrip('/')}/oauth/google/start?user_id={interaction.user.id}"

            view = discord.ui.View(timeout=180)
            view.add_item(discord.ui.Button(label="구글 로그인 하러 가기", emoji="🔗", url=url))

            await _send_embed(
                interaction,
                ui.info_embed(
                    "아래 버튼을 눌러 구글 로그인과 권한 동의를 완료해주세요.\n"
                    "연동을 마치면 `/일정추가`를 사용할 수 있어요.",
                    title="🔗 구글 계정 연동",
                ),
                ephemeral=True,
                view=view,
            )


        # 11) 일정 추가
        @self.tree.command(name="일정추가", description="구글 캘린더에 일정을 추가합니다.(기본 1시간)")
        @app_commands.describe(제목="일정 제목", 날짜="YYYY-MM-DD", 시간="HH:MM (24시간제)")
        async def add_event(interaction: discord.Interaction, 제목: str, 날짜: str, 시간: str):

            t0 = pytime.perf_counter()
            print("[add_event] entered")

            await interaction.response.defer(ephemeral=True)
            print(f"[add_event] deferred in {pytime.perf_counter()-t0:.3f}s")

            # 1) 입력 검증 (UX + 서버 보호)
            problem = ui.validate_datetime(날짜, 시간)
            if problem:
                await interaction.followup.send(embed=ui.error_embed(problem), ephemeral=True)
                return

            ok, msg = await ui.request_add_event(interaction.user.id, 제목, 날짜, 시간)
            await interaction.followup.send(
                embed=(
                    ui.success_embed(msg, title="📅 일정을 추가했어요")
                    if ok
                    else ui.error_embed(msg, title="📅 일정 추가 실패")
                ),
                ephemeral=True,
            )

        # sync: 개발 중엔 길드 싱크(즉시 반영) 강추
        guild = discord.Object(id=settings.test_guild_id)
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)

        # 운영으로 전역 등록할 거면 아래 사용(반영 지연 가능)
        # await self.tree.sync()

        print("setup_hook 끝남...")

    # ======= 스케줄러 =======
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
        self.ids = {g.id for g in self.guilds}

        # ✅ /명령어를 쳐야 시작되는 문제 방지: 여기서 시작
        if not self.run_jobs.is_running():
            self.run_jobs.start()

    async def on_guild_join(self, guild: discord.Guild):
        channel_id = ui.first_sendable_channel_id(guild)
        if channel_id is None:
            print("보낼 수 있는 채널을 찾지 못했습니다. 권한을 확인해주세요.")
            return

        guilds_service.add_guild(guild.id, channel_id)
        print(f"서버(id:{guild.id})에 입장합니다.\n기본 채널id:{channel_id}")

        channel = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
        await channel.send(embed=ui.welcome_embed())

    async def on_guild_remove(self, guild: discord.Guild):
        guilds_service.erase_guild(guild.id)

    def run(self):
        return super().run(settings.discord_bot_token)

    # ======= 공지 발송 =======
    async def send_notice(self):
        try:
            print("크롤링을 시작합니다...")
            if not settings.site_list:
                raise Exception("site_list 비었음")

            for i, site_name in enumerate(settings.site_list, start=1):
                print(f"{i}번째 사이트 크롤링 중...")

                try:
                    # ✅ blocking 크롤링/requests 작업을 별도 스레드로 보냄
                    notices = await asyncio.to_thread(notices_service.get_message, site_name)
                except Exception as exc:
                    print(f"공지 메세지 가져오는 중 오류 발생!\n에러메세지:{exc}")
                    continue

                if not notices:
                    continue

                try:
                    follower_channel_ids = subscriptions_service.get_followers(site_name)
                except Exception as exc:
                    print(f"구독 채널 조회 중 오류 발생!\n에러메세지:{exc}")
                    continue

                for channel_id in follower_channel_ids:
                    if channel_id is None:
                        print("channel_id is Empty!")
                        continue

                    try:
                        channel = self.get_channel(channel_id)
                        if channel is None:
                            channel = await self.fetch_channel(channel_id)

                        for notice in notices:
                            files: list[discord.File] = []

                            # ✅ 이미지 바이트 -> discord.File 변환도 to_thread로 분리
                            for img in notice.images or []:
                                if not img:
                                    continue
                                try:
                                    converted = await asyncio.to_thread(
                                        notices_service.byte_to_image, img
                                    )

                                    if not converted:
                                        continue
                                    if isinstance(converted, list):
                                        files.extend(converted)
                                    else:
                                        files.append(converted)

                                except Exception as exc:
                                    print(f"이미지 변환 실패: {exc}")
                                    continue

                            # 이미지가 여러 장이면 파일명이 겹치므로(모두 image0.xxx) 다시 매긴다.
                            # 첫 장은 임베드 본문 이미지로 붙인다. (디스코드 첨부 상한 10개)
                            files = files[:10]
                            for idx, file in enumerate(files):
                                ext = file.filename.rsplit(".", 1)[-1]
                                file.filename = f"notice_image_{idx}.{ext}"

                            embed = ui.notice_embed(
                                notice,
                                site_name,
                                image_filename=files[0].filename if files else None,
                                attachment_count=len(files),
                            )

                            try:
                                await channel.send(
                                    embed=embed,
                                    files=files,
                                    view=ui.NoticeLinkView(notice.url),
                                )

                            except discord.HTTPException as e:
                                print(f"[메시지 전송실패] channel_id={channel_id} err={e}")

                    except discord.Forbidden:
                        print(f"[권한없음] channel_id={channel_id}")
                    except discord.NotFound:
                        print(f"[채널없음] channel_id={channel_id}")
                    except discord.HTTPException as e:
                        print(f"[채널 접근/전송실패] channel_id={channel_id} err={e}")
                    except Exception as exc:
                        print(f"[알 수 없는 오류] channel_id={channel_id} err={exc}")

            print("공지 발송이 완료되었습니다!")

        except Exception as exc:
            print(f"예외 발생!! 사유 : {exc}")

    # (선택) 프리픽스(!) 에러 핸들러는 슬래시에 영향 없음
    async def on_command_error(self, ctx: commands.Context, error: Exception):
        if isinstance(error, commands.CommandNotFound):
            raw = ctx.message.content.strip()
            await ctx.send(
                f"알 수 없는 명령어입니다: `{raw}`\n"
                f"`!help`로 사용 가능한 명령어를 확인해 주세요."
            )
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"인자가 부족합니다. 사용법: `{ctx.prefix}{ctx.command} {ctx.command.signature}`")
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send("인자 형식이 올바르지 않습니다. `!help`로 사용법을 확인해 주세요.")
            return
        raise error