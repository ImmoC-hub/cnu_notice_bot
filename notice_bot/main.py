from __future__ import annotations

import asyncio

import uvicorn

from presentation.bot import CNU_NOTICE_BOT
from presentation.web import app as web_app
from service import notices_service
from config import settings


async def main():
    notices_service.init_bot()

    notice_bot = CNU_NOTICE_BOT()
    server = uvicorn.Server(
        uvicorn.Config(web_app, host="0.0.0.0", port=8000, reload=False)
    )

    try:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(notice_bot.start(settings.discord_bot_token))
            tg.create_task(server.serve())
    finally:
        if not notice_bot.is_closed():
            await notice_bot.close()


if __name__ == "__main__":
    asyncio.run(main())
