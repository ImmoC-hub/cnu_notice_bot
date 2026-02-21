from data import db_manager
from config import settings

def subscribe(guild_id:int, site:str, subscription:bool)->str:
    if not site in settings.site_list:
        return "잘못된 웹사이트 명입니다."
    user = db_manager.read_follow(guild_id, site)
    
    if not user:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."

    return db_manager.subscribe(guild_id,site,subscription)


# 특정 사이트에서의 공지를 전달받길 원하는 guild들의 channel_id 반환
def get_follower(site:str)->list[int]:
    return db_manager.read_channel_ids_by_site(site)