"""슬랙 봇 (Socket Mode).
Socket Mode : 공인 IP나 HTTPS 인증서가 필요 없어서 라즈베리파이처럼 공유기 뒤에 있는 기기에서도 그대로 돈다.
"""

from __future__ import annotations

import asyncio
import zoneinfo
from datetime import datetime, time, timedelta

from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.aiohttp import AsyncSocketModeHandler
from slack_sdk.errors import SlackApiError

from config import settings
from data.cyber_crawler import CyberError
from presentation import ui
from service import (
    cyber_service,
    feed_service,
    notices_service,
    site_registration_service,
    subscriptions_service,
    teams_service,
)

KST = zoneinfo.ZoneInfo("Asia/Seoul")

# 하루 네 번 크롤링한다. (디스코드 tasks.loop을 직접 구현한 것)
RUN_TIMES = [time(9, 0), time(12, 0), time(15, 0), time(18, 0)]

# 슬랙 첨부 상한을 고려한 이미지 장수 제한
_MAX_IMAGES = 10


def _seconds_until_next_run(now: datetime | None = None) -> float:
    now = now or datetime.now(KST)
    candidates = []
    for base in (now.date(), now.date() + timedelta(days=1)):
        for t in RUN_TIMES:
            moment = datetime.combine(base, t, tzinfo=KST)
            if moment > now:
                candidates.append(moment)
    nxt = min(candidates)
    print(f"[스케줄러] 다음 실행 예정: {nxt:%Y-%m-%d %H:%M} (KST)")
    return (nxt - now).total_seconds()


def _team_of(body: dict) -> str:
    """슬래시 명령과 블록 액션의 payload 모양이 달라서 둘 다 받아준다."""
    team = body.get("team")
    if isinstance(team, dict) and team.get("id"):
        return team["id"]
    return body.get("team_id") or ""


def _user_of(body: dict) -> str:
    user = body.get("user")
    if isinstance(user, dict) and user.get("id"):
        return user["id"]
    return body.get("user_id") or ""


def _channel_of(body: dict) -> str:
    channel = body.get("channel")
    if isinstance(channel, dict) and channel.get("id"):
        return channel["id"]
    return body.get("channel_id") or ""


class CNU_NOTICE_BOT:
    def __init__(self):
        # Socket Mode에서는 슬랙이 우리 쪽으로 HTTP 요청을 보내는 게 아니라
        # 우리가 슬랙으로 인증된 소켓을 걸기 때문에, 요청 서명을 검증할 일이
        # 없다. (검증을 켜두면 signing_secret이 없다고 생성 단계에서 죽는다)
        self.app = AsyncApp(
            token=settings.slack_bot_token,
            request_verification_enabled=False,
            raise_error_for_unhandled_request=False,
        )
        self.client = self.app.client
        self.bot_user_id: str | None = None
        self.bot_id: str | None = None
        self._handler: AsyncSocketModeHandler | None = None
        self._closed = False
        self._register_handlers()

    # ======= 수명 주기 =======

    async def start(self):
        auth = await self.client.auth_test()
        self.bot_user_id = auth["user_id"]
        # 인박스에서 봇 자신이 쓴 글을 걸러내려면 봇 계정 ID(U...)와
        # 앱 자격으로 쓸 때 붙는 봇 ID(B...)가 둘 다 필요하다.
        self.bot_id = auth.get("bot_id")
        print(f"[부팅] {auth['user']} ({auth['team']}) 로 로그인했습니다.")
        print("[부팅] Run Notice_Bot...")

        # 꺼져 있는 동안 인박스에 쌓인 요약이 있으면 먼저 처리하고 시작한다.
        if feed_service.is_enabled():
            try:
                await self.catch_up_feed()
            except Exception as exc:
                print(f"[피드] 시작 시 인박스 확인 실패: {exc}")

        self._handler = AsyncSocketModeHandler(self.app, settings.slack_app_token)
        await self._handler.start_async()

    async def close(self):
        if self._closed:
            return
        self._closed = True
        if self._handler is not None:
            try:
                await self._handler.close_async()
            except Exception as exc:
                print(f"[종료] 소켓 정리 중 오류: {exc}")

    def is_closed(self) -> bool:
        return self._closed

    async def run_scheduler(self):
        """정해진 시각마다 크롤링/발송을 돌린다."""
        while True:
            await asyncio.sleep(_seconds_until_next_run())
            try:
                await self.run_jobs()
            except Exception as exc:
                print(f"[스케줄러] 작업 중 예외 발생: {exc}")
            # 같은 시각에 두 번 돌지 않도록 잠깐 넘긴다.
            await asyncio.sleep(60)

    async def run_jobs(self):
        await self.send_notice()
        await self.send_cyber_notice()
        await self.send_cyber_homework()
        await self.catch_up_feed()

    # ======= 도우미 =======

    def _is_admin(self, team_id: str) -> bool:
        return bool(settings.admin_team_id) and team_id == settings.admin_team_id

    async def _open_dm(self, user_id: str) -> str | None:
        try:
            res = await self.client.conversations_open(users=user_id)
            return res["channel"]["id"]
        except SlackApiError as exc:
            print(f"[DM] 대화방을 열지 못했습니다. user_id={user_id} err={exc}")
            return None

    async def _resolve_target(self, target: str) -> str | None:
        """U로 시작하면 사람이니 DM 채널을 열고, 아니면 채널 ID 그대로 쓴다."""
        if target.startswith("U"):
            return await self._open_dm(target)
        return target

    # ======= 핸들러 등록 =======

    def _register_handlers(self):
        app = self.app

        async def show_panel(body, respond=None, client=None):
            team_id = _team_of(body)
            status = teams_service.get_status(team_id)
            blocks = ui.panel_blocks(status, is_admin=self._is_admin(team_id))

            if respond is not None:
                await respond(blocks=blocks, text="공지봇 패널", replace_original=True)
                return

            await (client or self.client).chat_postEphemeral(
                channel=_channel_of(body),
                user=_user_of(body),
                blocks=blocks,
                text="공지봇 패널",
            )

        # --- 진입점: 슬래시 명령 ---
        @app.command(settings.slack_command)
        async def on_command(ack, body, client, logger):
            await ack()
            print(
                f"[명령어 수신] {settings.slack_command} "
                f"user={_user_of(body)} team={_team_of(body)} channel={_channel_of(body)}"
            )
            try:
                await client.chat_postEphemeral(
                    channel=_channel_of(body),
                    user=_user_of(body),
                    blocks=ui.panel_blocks(
                        teams_service.get_status(_team_of(body)),
                        is_admin=self._is_admin(_team_of(body)),
                    ),
                    text="공지봇 패널",
                )
            except SlackApiError as exc:
                # 봇이 없는 채널에서는 ephemeral을 못 보내므로 DM으로 대신 보낸다.
                logger.warning(f"패널 전송 실패, DM으로 대체합니다: {exc}")
                dm = await self._open_dm(_user_of(body))
                if dm:
                    await client.chat_postMessage(
                        channel=dm,
                        blocks=ui.panel_blocks(
                            teams_service.get_status(_team_of(body)),
                            is_admin=self._is_admin(_team_of(body)),
                        ),
                        text="공지봇 패널",
                    )

        # --- 진입점: 멘션 ---
        @app.event("app_mention")
        async def on_mention(body, client):
            event = body.get("event") or {}
            await client.chat_postEphemeral(
                channel=event.get("channel"),
                user=event.get("user"),
                blocks=ui.panel_blocks(
                    teams_service.get_status(_team_of(body)),
                    is_admin=self._is_admin(_team_of(body)),
                ),
                text="공지봇 패널",
            )

        # --- 봇이 채널에 초대되면 자동 등록 ---
        @app.event("message")
        async def on_inbox_message(body, logger):
            """루틴이 인박스 채널에 올린 요약을 받아 바로 발송한다."""
            event = body.get("event", {}) or {}

            if not feed_service.is_enabled():
                return
            if not feed_service.is_inbox(event.get("channel", "")):
                return

            await self._consume_feed_message(event, source="이벤트")

        @app.event("member_joined_channel")
        async def on_join(body, client):
            event = body.get("event") or {}
            if event.get("user") != self.bot_user_id:
                return

            team_id = _team_of(body)
            channel_id = event.get("channel")
            if not team_id or not channel_id:
                return

            if teams_service.is_registered(team_id):
                print(f"[초대] 이미 등록된 워크스페이스입니다. team={team_id}")
                return

            teams_service.add_team(team_id, channel_id)
            print(f"[초대] 워크스페이스 등록 완료. team={team_id} channel={channel_id}")
            try:
                await client.chat_postMessage(
                    channel=channel_id, blocks=ui.welcome_blocks(), text="공지봇 등록 완료"
                )
            except SlackApiError as exc:
                print(f"[초대] 환영 메세지 전송 실패: {exc}")

        # --- 패널 되돌아가기 ---
        @app.action(ui.ACT_OPEN_PANEL)
        async def on_open_panel(ack, body, respond):
            await ack()
            await show_panel(body, respond=respond)

        # --- 원문 보기 버튼(URL 버튼도 액션 이벤트를 보내므로 ack만 한다) ---
        @app.action(ui.ACT_NOTICE_LINK)
        async def on_notice_link(ack):
            await ack()

        # --- 구독 설정 ---
        @app.action(ui.ACT_SUBSCRIBE_OPEN)
        async def on_subscribe_open(ack, body, respond):
            await ack()
            team_id = _team_of(body)
            if not teams_service.is_registered(team_id):
                await respond(
                    blocks=ui.result_blocks(
                        "등록된 워크스페이스가 아닙니다. *워크스페이스 등록*을 먼저 눌러주세요.",
                        ok=False,
                    ),
                    text="등록 필요",
                    replace_original=True,
                )
                return

            await respond(
                blocks=ui.subscribe_blocks(
                    settings.site_list or [], teams_service.enabled_site_names(team_id)
                ),
                text="구독 설정",
                replace_original=True,
            )

        @app.action(ui.ACT_SUBSCRIBE_SELECT)
        async def on_subscribe_select(ack, body, respond, action):
            await ack()
            selected = [
                option["value"] for option in (action.get("selected_options") or [])
            ]
            message = subscriptions_service.apply_selection(_team_of(body), selected)
            await respond(blocks=ui.result_blocks(message), text=message, replace_original=True)

        # --- 기본 채널 ---
        @app.action(ui.ACT_BASE_CHANNEL_OPEN)
        async def on_base_channel_open(ack, body, respond):
            await ack()
            status = teams_service.get_status(_team_of(body))
            await respond(
                blocks=ui.base_channel_blocks(status["channel_id"] if status else None),
                text="기본 채널 변경",
                replace_original=True,
            )

        @app.action(ui.ACT_BASE_CHANNEL_SELECT)
        async def on_base_channel_select(ack, body, respond, action):
            await ack()
            channel_id = action.get("selected_conversation")
            message = teams_service.set_base_channel(_team_of(body), channel_id)
            await respond(blocks=ui.result_blocks(message), text=message, replace_original=True)

        # --- 현재 설정 / 도움말 / 등록 ---
        @app.action(ui.ACT_SHOW_STATUS)
        async def on_show_status(ack, body, respond):
            await ack()
            await respond(
                blocks=ui.status_blocks(teams_service.get_status(_team_of(body))),
                text="현재 설정",
                replace_original=True,
            )

        @app.action(ui.ACT_SHOW_HELP)
        async def on_show_help(ack, respond):
            await ack()
            await respond(blocks=ui.help_blocks(), text="도움말", replace_original=True)

        @app.action(ui.ACT_REGISTER_TEAM)
        async def on_register_team(ack, body, respond):
            await ack()
            team_id = _team_of(body)
            channel_id = _channel_of(body)
            if not channel_id:
                await respond(
                    blocks=ui.result_blocks(
                        "채널 안에서 눌러주세요. 그 채널이 기본 채널이 됩니다.", ok=False
                    ),
                    text="등록 실패",
                    replace_original=True,
                )
                return

            message = teams_service.add_team(team_id, channel_id)
            await respond(blocks=ui.result_blocks(message), text=message, replace_original=True)

        # --- 사이트별 채널 (모달) ---
        @app.action(ui.ACT_SITE_CHANNEL_OPEN)
        async def on_site_channel_open(ack, body, client, respond):
            await ack()
            if not settings.site_list:
                await respond(
                    blocks=ui.result_blocks("등록된 사이트가 없습니다.", ok=False),
                    text="사이트 없음",
                    replace_original=True,
                )
                return
            await client.views_open(
                trigger_id=body["trigger_id"],
                view=ui.site_channel_modal(settings.site_list),
            )

        @app.view(ui.VIEW_SITE_CHANNEL)
        async def on_site_channel_submit(ack, body, view):
            site_name = ui.view_value(view, ui.BLK_SITE)
            channel_id = ui.view_value(view, ui.BLK_CHANNEL)
            message = subscriptions_service.set_channel(
                _team_of(body), site_name, channel_id
            )
            await ack(
                response_action="update",
                view=ui.modal_result("완료", f"✅ {message}"),
            )

        # --- 관리자: 지금 발송 ---
        @app.action(ui.ACT_SEND_NOW)
        async def on_send_now(ack, body, respond):
            await ack()
            if not self._is_admin(_team_of(body)):
                await respond(
                    blocks=ui.result_blocks("관리자 워크스페이스에서만 쓸 수 있습니다.", ok=False),
                    text="권한 없음",
                    replace_original=True,
                )
                return

            await respond(
                blocks=ui.result_blocks(
                    "크롤링을 시작했습니다. 새 공지가 있으면 각 채널로 갑니다."
                ),
                text="발송 시작",
                replace_original=True,
            )
            # 슬랙은 3초 안에 응답해야 하므로 실제 작업은 백그라운드로 넘긴다.
            asyncio.create_task(self._safe_run_jobs())

        # --- 관리자: 사이트 등록 (모달) ---
        @app.action(ui.ACT_REGISTER_SITE_OPEN)
        async def on_register_site_open(ack, body, client, respond):
            await ack()
            if not self._is_admin(_team_of(body)):
                await respond(
                    blocks=ui.result_blocks("관리자 워크스페이스에서만 쓸 수 있습니다.", ok=False),
                    text="권한 없음",
                    replace_original=True,
                )
                return
            await client.views_open(
                trigger_id=body["trigger_id"], view=ui.register_site_modal()
            )

        @app.view(ui.VIEW_REGISTER_SITE)
        async def on_register_site_submit(ack, body, view, client):
            site_name = ui.view_value(view, ui.BLK_SITE_NAME)
            list_url = ui.view_value(view, ui.BLK_LIST_URL)
            detail_url = ui.view_value(view, ui.BLK_DETAIL_URL)

            # 크롤링 + LLM이라 3초를 넘기므로, 일단 '처리 중' 화면으로 응답한 뒤
            # 끝나면 같은 모달을 갱신한다.
            await ack(
                response_action="update",
                view=ui.modal_result("등록 중", "⏳ 사이트를 분석하고 있습니다. 잠시만 기다려주세요."),
            )
            asyncio.create_task(
                self._register_site_task(
                    client, body["view"]["id"], site_name, list_url, detail_url
                )
            )

    async def _safe_run_jobs(self):
        try:
            await self.run_jobs()
        except Exception as exc:
            print(f"[수동 발송] 작업 중 예외 발생: {exc}")

    async def _register_site_task(
        self, client, view_id: str, site_name: str, list_url: str, detail_url: str
    ):
        try:
            ok, message = await asyncio.to_thread(
                site_registration_service.register_site, site_name, list_url, detail_url
            )
        except Exception as exc:
            ok, message = False, f"등록 중 오류가 발생했습니다.\n{exc}"

        if ok:
            # 새 사이트가 생겼으니 메모리의 사이트 목록도 갱신한다.
            notices_service.init_bot()

        try:
            await client.views_update(
                view_id=view_id,
                view=ui.modal_result(
                    "완료" if ok else "실패", f"{'✅' if ok else '⚠️'} {message}"
                ),
            )
        except SlackApiError as exc:
            print(f"[사이트등록] 결과 화면 갱신 실패: {exc}")

    # ======= 공지 발송 =======

    async def send_notice(self):
        try:
            print("[공지 발송] 크롤링을 시작합니다...")
            if not settings.site_list:
                raise Exception("[공지 발송] site_list 비었음")

            for i, site_name in enumerate(settings.site_list, start=1):
                print(f"[공지 발송] {i}번째 사이트 크롤링 중...")

                try:
                    # 크롤링/requests는 blocking이라 별도 스레드로 보낸다.
                    notices = await asyncio.to_thread(
                        notices_service.get_message, site_name
                    )
                except Exception as exc:
                    print(f"공지 메세지 가져오는 중 오류 발생!\n에러메세지:{exc}")
                    continue

                if not notices:
                    continue

                try:
                    channel_ids = subscriptions_service.get_followers(site_name)
                except Exception as exc:
                    print(f"구독 채널 조회 중 오류 발생!\n에러메세지:{exc}")
                    continue

                # 같은 채널을 두 번 구독한 경우 중복 발송을 막는다.
                for channel_id in dict.fromkeys(c for c in channel_ids if c):
                    await self._post_notices(channel_id, site_name, notices)

            print("공지 발송이 완료되었습니다!")

        except Exception as exc:
            print(f"예외 발생!! 사유 : {exc}")

    async def _post_notices(
        self, channel_id: str, site_name: str, notices: list
    ) -> None:
        for notice in notices:
            images = [img for img in (notice.images or []) if img][:_MAX_IMAGES]

            try:
                result = await self.client.chat_postMessage(
                    channel=channel_id,
                    blocks=ui.notice_blocks(
                        notice, site_name, attachment_count=len(images)
                    ),
                    text=ui.notice_fallback(notice, site_name),
                    unfurl_links=False,
                    unfurl_media=False,
                )
            except SlackApiError as exc:
                error = exc.response.get("error")
                print(f"[메시지 전송실패] channel_id={channel_id} err={error}")
                # 채널이 없거나 봇이 들어가 있지 않으면 이 채널은 통째로 포기한다.
                if error in ("channel_not_found", "not_in_channel", "is_archived"):
                    return
                continue
            except Exception as exc:
                print(f"[알 수 없는 오류] channel_id={channel_id} err={exc}")
                continue

            await self._upload_images(channel_id, result.get("ts"), images)

    async def _upload_images(self, channel_id: str, thread_ts, images: list) -> None:
        """본문 이미지는 공지 메세지의 스레드에 올린다. (채널이 지저분해지지 않게)"""
        for idx, image in enumerate(images):
            ext = notices_service.image_ext(image)
            if not ext:
                print(f"[이미지] 지원하지 않는 형식이라 건너뜁니다. idx={idx}")
                continue
            try:
                await self.client.files_upload_v2(
                    channel=channel_id,
                    thread_ts=thread_ts,
                    file=bytes(image),
                    filename=f"notice_image_{idx}.{ext}",
                )
            except SlackApiError as exc:
                print(f"[이미지 업로드 실패] channel_id={channel_id} err={exc.response.get('error')}")
            except Exception as exc:
                print(f"[이미지 업로드 실패] channel_id={channel_id} err={exc}")

    # ======= 사이버캠퍼스 공지/과제 발송 =======

    def _cyber_homework_channel(self) -> str:
        """과제를 받을 채널. 따로 지정하지 않았으면 공지와 같은 채널로 보낸다."""
        return settings.cyber_homework_channel_id or settings.cyber_notice_channel_id

    async def send_cyber_notice(
        self, *, only_channel: str | None = None
    ) -> tuple[int | None, str]:
        """수강 과목 공지를 지정된 채널로 보낸다.

        개인 계정으로 로그인해 가져오는 정보라 워크스페이스 구독 대상으로 두지 않고,
        .env에 직접 적어둔 채널(CYBER_NOTICE_CHANNEL_ID)로만 보낸다.
        돌려주는 값은 (보낸 공지 수, 사람이 읽을 메세지). 실패하면 (None, 사유).
        """
        return await self._send_cyber(
            cyber_service.get_message,
            only_channel or settings.cyber_notice_channel_id,
            site_name=cyber_service.SITE_NAME,
            label="공지",
            env_name="CYBER_NOTICE_CHANNEL_ID",
        )

    async def send_cyber_homework(
        self, *, only_channel: str | None = None
    ) -> tuple[int | None, str]:
        """수강 과목 과제를 지정된 채널로 보낸다.

        CYBER_HOMEWORK_CHANNEL_ID를 채우면 공지와 다른 채널로 갈라 받을 수 있고,
        비워두면 공지와 같은 채널로 간다. 어느 쪽이든 공지와 별개의 메세지로 나간다.
        """
        return await self._send_cyber(
            cyber_service.get_homework_message,
            only_channel or self._cyber_homework_channel(),
            site_name=cyber_service.HOMEWORK_SITE_NAME,
            label="과제",
            env_name="CYBER_HOMEWORK_CHANNEL_ID",
        )

    async def _send_cyber(
        self,
        collect,
        target: str,
        *,
        site_name: str,
        label: str,
        env_name: str,
    ) -> tuple[int | None, str]:
        if not cyber_service.is_enabled():
            return None, "사이버캠퍼스 기능이 꺼져 있습니다. `.env`의 `CYBER_ENABLED`를 확인해주세요."

        if not target:
            return None, f"받을 채널이 없습니다. `.env`의 `{env_name}`를 설정해주세요."

        print(f"사이버캠퍼스 {label} 크롤링을 시작합니다...")
        try:
            notices = await asyncio.to_thread(collect)
        except CyberError as exc:
            print(f"[사이버캠퍼스] {label} 크롤링 실패: {exc}")
            return None, f"{label}를 가져오지 못했습니다.\n{exc}"
        except Exception as exc:
            print(f"[사이버캠퍼스] 알 수 없는 오류: {exc}")
            return None, f"{label}를 가져오는 중 오류가 발생했습니다.\n{exc}"

        if not notices:
            return 0, f"새로 올라온 사이버캠퍼스 {label}가 없습니다."

        channel_id = await self._resolve_target(target)
        if not channel_id:
            return None, f"채널({target})을 찾지 못했습니다."

        await self._post_notices(channel_id, site_name, notices)

        print(f"사이버캠퍼스 {label} {len(notices)}건 발송 완료!")
        return len(notices), f"새 {label} {len(notices)}건을 보냈습니다."

    # ======= 루틴 요약 피드 발송 =======

    def _feed_targets(self, kind: str) -> list[str]:
        targets = (
            settings.feed_channel_ids_by_kind.get(kind, [])
            or settings.feed_channel_ids
            or ([settings.admin_channel_id] if settings.admin_channel_id else [])
        )
        return list(dict.fromkeys(t for t in targets if t))

    def _is_self(self, message: dict) -> bool:
        """봇이 인박스에 남긴 글을 자기가 다시 읽는 것을 막는다."""
        user = message.get("user")
        bot_id = message.get("bot_id")
        return bool(
            (user and user == self.bot_user_id) or (bot_id and bot_id == self.bot_id)
        )

    async def _consume_feed_message(self, message: dict, *, source: str) -> int:
        """인박스 메세지 하나를 걸러 처리한다. 이벤트와 따라잡기가 같이 쓴다."""
        if not feed_service.is_readable(message):
            return 0
        if self._is_self(message):
            return 0

        author = feed_service.author_of(message)
        if not feed_service.is_allowed_author(author):
            print(f"[피드] 허용되지 않은 작성자라 무시합니다. ({source}) author={author}")
            return 0

        return await self._handle_feed_text(feed_service.text_of(message))

    async def _handle_feed_text(self, text: str) -> int:
        """인박스 메세지 하나를 처리한다. 돌려주는 값은 실제로 보낸 항목 수."""
        try:
            kind, label, items = await asyncio.to_thread(feed_service.take_new, text)
        except Exception as exc:
            print(f"[피드] 파싱 실패: {exc}")
            return 0

        if not items:
            # 조용히 사라지면 원인을 못 찾는다. 무엇 때문에 안 나갔는지는 남긴다.
            if not label:
                head = " ".join((text or "").split())[:120]
                print(f"[피드] 요약 JSON을 찾지 못했습니다. 앞부분={head!r}")
            return 0

        targets = self._feed_targets(kind)
        if not targets:
            print("[피드] 받을 곳이 없습니다. .env의 FEED_CHANNEL_IDS를 확인해주세요.")
            await asyncio.to_thread(feed_service.forget, kind, items)
            return 0

        # 어느 채널로도 못 간 항목은 '보냄' 기록에서 지워 다음 따라잡기 때 다시 시도한다.
        undelivered = {item.url: item for item in items}
        for target in targets:
            channel_id = await self._resolve_target(target)
            if not channel_id:
                continue
            for item in await self._post_feed(channel_id, label, items):
                undelivered.pop(item.url, None)

        if undelivered:
            print(f"[피드] {label} {len(undelivered)}건을 보내지 못했습니다. 다음에 다시 시도합니다.")
            await asyncio.to_thread(
                feed_service.forget, kind, list(undelivered.values())
            )

        sent = len(items) - len(undelivered)
        if sent:
            print(f"[피드] {label} {sent}건 발송 완료!")
        return sent

    async def catch_up_feed(self) -> tuple[int | None, str]:
        """인박스에 밀려 있는 메세지를 훑어 아직 안 보낸 것을 발송한다.

        메세지 이벤트만 믿으면 봇이 꺼져 있는 동안 올라온 요약을 영영 놓친다.
        그래서 시작할 때와 발송 시각마다 최근 메세지를 다시 확인한다.
        (이미 보낸 항목은 id로 걸러지므로 두 번 보내지 않는다)
        """
        if not feed_service.is_enabled():
            return None, "루틴 피드가 꺼져 있습니다. `.env`의 `FEED_ENABLED`를 확인해주세요."

        try:
            res = await self.client.conversations_history(
                channel=settings.feed_inbox_channel_id,
                limit=settings.feed_history_limit,
            )
        except SlackApiError as exc:
            error = exc.response.get("error")
            print(f"[피드] 인박스를 읽지 못했습니다. err={error}")
            return None, f"인박스 채널을 읽지 못했습니다. ({error})"

        sent = 0
        # 오래된 것부터 처리해야 발송 순서가 올라온 순서와 같아진다.
        for message in reversed(res.get("messages", []) or []):
            sent += await self._consume_feed_message(message, source="따라잡기")

        if not sent:
            return 0, "새로 올라온 루틴 요약이 없습니다."
        return sent, f"루틴 요약 {sent}건을 보냈습니다."

    async def _post_feed(self, channel_id: str, label: str, items: list) -> list:
        """한 채널로 발송하고, 실제로 보낸 항목만 돌려준다."""
        posted = []
        for item in items:
            try:
                await self.client.chat_postMessage(
                    channel=channel_id,
                    blocks=ui.feed_blocks(item, label),
                    text=ui.feed_fallback(item, label),
                    unfurl_links=False,
                    unfurl_media=False,
                )
            except SlackApiError as exc:
                error = exc.response.get("error")
                print(f"[피드 전송실패] channel_id={channel_id} title={item.title!r} err={error}")
                # 채널 자체를 못 쓰는 상황이면 남은 항목도 마찬가지다.
                if error in ("channel_not_found", "not_in_channel", "is_archived"):
                    return posted
            except Exception as exc:
                print(f"[피드 전송실패] channel_id={channel_id} title={item.title!r} err={exc}")
            else:
                posted.append(item)
        return posted
