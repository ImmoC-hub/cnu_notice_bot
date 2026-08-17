from __future__ import annotations

import asyncio

import uvicorn

from presentation.bot import CNU_NOTICE_BOT
from presentation.tray import start_tray
from presentation.web import app as web_app
from service import notices_service
from config import settings


async def main():
    notices_service.init_bot()

    notice_bot = CNU_NOTICE_BOT()
    server = uvicorn.Server(
        uvicorn.Config(web_app, host="0.0.0.0", port=8000, reload=False)
    )

    # 트레이 메뉴의 '종료'는 다른 스레드에서 불리므로 루프로 넘겨준다.
    loop = asyncio.get_running_loop()
    shutdown = asyncio.Event()
    icon = start_tray(lambda: loop.call_soon_threadsafe(shutdown.set))

    bot_task = asyncio.create_task(notice_bot.start(settings.discord_bot_token))
    server_task = asyncio.create_task(server.serve())
    shutdown_task = asyncio.create_task(shutdown.wait())

    tasks = [bot_task, server_task, shutdown_task]

    try:
        # 셋 중 하나라도 끝나면(= 봇/서버가 죽거나 종료를 눌렀으면) 나머지를 정리한다.
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

        # 먼저 정상 종료를 요청하고 기다린다. 바로 cancel하면 uvicorn이
        # lifespan을 정리하다 CancelledError 트레이스를 남긴다.
        server.should_exit = True
        if not notice_bot.is_closed():
            await notice_bot.close()
        await asyncio.wait([bot_task, server_task], timeout=10)

        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

        for task in (bot_task, server_task):
            if task.done() and not task.cancelled():
                task.result()  # 예외가 있었다면 여기서 드러난다
    finally:
        if icon is not None:
            icon.stop()
        if not notice_bot.is_closed():
            await notice_bot.close()


if __name__ == "__main__":
    asyncio.run(main())
