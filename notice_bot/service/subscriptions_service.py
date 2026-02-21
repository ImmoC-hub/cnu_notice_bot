from data import db_manager
from config import settings

def subscribe(guild_id:int, site_name:str, enabled:bool)->str:
    site_list = db_manager.read_all_site_name()
    if not site_name in site_list:
        return "잘못된 웹사이트 명입니다."
    user = db_manager.read_follow(guild_id, site_name)
    
    if not user:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."

    return db_manager.subscribe(guild_id,site_name,enabled)


def set_channel(guild_id:int, site_name:str, channel_id:int)->str:
    
    site_list = db_manager.read_all_site_name()
    if not site_name in site_list:
        return "잘못된 웹사이트 명입니다."
    
    return db_manager.set_channel(guild_id,site_name,channel_id)


# 특정 사이트에서의 공지를 전달받길 원하는 guild들의 channel_id 반환
def get_followers(site_name:str)->list[int]:
    subscriptions = db_manager.get_subscribers_by_site(site_name)
    ids = {lambda x : x.channel_id for x in subscriptions}

    return ids