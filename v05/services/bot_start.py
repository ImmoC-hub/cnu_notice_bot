from v05.data.db_manager import init_db
from v05.config import Settings

def bot_start(settings:Settings):
    print("DB 시작 중...")
    init_db(settings)
    print("DB 생성을 완료했습니다.")
