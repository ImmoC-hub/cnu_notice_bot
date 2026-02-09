from v05.presentation.bot import CNU_NOTICE_BOT
from v05.config import settings_com

bot = CNU_NOTICE_BOT()
bot.run(settings_com.dicord_token)