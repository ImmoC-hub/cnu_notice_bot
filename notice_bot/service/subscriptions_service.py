from data import db_manager
from config import settings

def subscribe(guild_id:int, site:str, subscription:bool)->str:
    site_list = db_manager.read_all_site_name()
    if not site in site_list:
        return "잘못된 웹사이트 명입니다."
    user = db_manager.read_follow(guild_id, site)
    
    if not user:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."

    return db_manager.subscribe(guild_id,site,subscription)


def set_channel(guild_id:int, site:str, channel_id:int)->str:
    
    site_list = db_manager.read_all_site_name()
    if not site in site_list:
        return "잘못된 웹사이트 명입니다."
    
    return db_manager.set_channel(guild_id,site,channel_id)


# 특정 사이트에서의 공지를 전달받길 원하는 guild들의 channel_id 반환
def get_followers(site:str)->list[int]:
    subscriptions = {lambda x: x.guild_id:x.channel_id for x in db_manager.get_subscribers_by_site(site)}
    all_followers = set(subscriptions.keys())
    agreements = {lambda x : x.guild_id for x in db_manager.read_all_receiver()}

    fake_followers = all_followers - agreements
    real_followers = all_followers - fake_followers

    ids = []

    for real_follower in real_followers:
        ids.append(subscriptions[real_follower])

    return ids