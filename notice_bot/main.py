from __future__ import annotations

import asyncio
import signal

from config import settings
from presentation.slack_bot import CNU_NOTICE_BOT
from service import notices_service


def _check_settings() -> bool:
    """토큰이 없으면 슬랙 SDK의 알아보기 힘든 오류 대신 안내를 띄운다."""
    missing = []
    if not settings.slack_bot_token:
        missing.append("SLACK_BOT_TOKEN (xoxb-로 시작)")
    if not settings.slack_app_token:
        missing.append("SLACK_APP_TOKEN (xapp-로 시작)")
    if not settings.db_path:
        missing.append("DB_PATH")

    if missing:
        print("[설정] .env에 아래 값이 비어 있어 실행할 수 없습니다:")
        for name in missing:
            print(f"  - {name}")
        print("  자세한 준비 절차는 README.txt의 [슬랙 앱 준비] 항목을 보세요.")
        return False

    if not settings.llm_api_key:
        # 요약은 실패해도 원문으로 발송되므로 경고만 하고 계속 간다.
        print("[설정] ANTHROPIC_API_KEY가 비어 있습니다. 요약 없이 원문만 발송됩니다.")

    return True


def _install_signal_handlers(loop: asyncio.AbstractEventLoop, shutdown: asyncio.Event):
    """systemd stop(SIGTERM)이나 Ctrl+C를 종료 이벤트로 넘긴다."""
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, shutdown.set)
        except (NotImplementedError, AttributeError, ValueError):
            # 윈도우 asyncio는 add_signal_handler를 지원하지 않는다.
            pass


async def main():
    if not _check_settings():
        return

    notices_service.init_bot()

    notice_bot = CNU_NOTICE_BOT()

    loop = asyncio.get_running_loop()
    shutdown = asyncio.Event()
    _install_signal_handlers(loop, shutdown)

    bot_task = asyncio.create_task(notice_bot.start(), name="slack-bot")
    scheduler_task = asyncio.create_task(notice_bot.run_scheduler(), name="scheduler")
    shutdown_task = asyncio.create_task(shutdown.wait(), name="shutdown")

    tasks = [bot_task, scheduler_task, shutdown_task]

    try:
        # 셋 중 하나라도 끝나면(= 봇이 죽거나 종료 신호를 받았으면) 나머지를 정리한다.
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

        await notice_bot.close()

        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

        for task in (bot_task, scheduler_task):
            if task.done() and not task.cancelled():
                task.result()  # 예외가 있었다면 여기서 드러난다
    finally:
        await notice_bot.close()


if __name__ == "__main__":
    asyncio.run(main())
