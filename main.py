from v05.presentation.bot import CNU_NOTICE_BOT
from v05.config import settings_com
from v05.services.bot_start import bot_start

bot_start(settings_com)
bot = CNU_NOTICE_BOT()
bot.run(settings_com.discord_token)
