from presentation import bot
from config import settings, sites

notice_bot = bot.CNU_NOTICE_BOT(settings,sites)
notice_bot.run()