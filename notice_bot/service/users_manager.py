from data import db_manager
from config import site_list

def add_user(guild_id:int,channel_id:int):
    db_manager.create_user(guild_id,channel_id)


def erase_user(guild_id:int):
    db_manager.delete_user(guild_id)


def want_message(guild_id:int, agree:bool)->str:
    current = db_manager.read_receive(guild_id)
    
    if current is None:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."

    if agree:
        if current: 
            return "이미 '공지 받기' 상태입니다."
        else:
            db_manager.update_receive(guild_id,agree)
            return "이제부터 공지를 받습니다."
    else:
        if current:
            db_manager.update_receive(guild_id,agree)
            return "이제부터 공지를 받지 않습니다."
        else:
            return "이미 '공지 받지 않기' 상태입니다."
    

def set_favor(guild_id:int, site:str, favor:bool)->str:
    if not site in site_list:
        return "잘못된 웹사이트 이름입니다."
    current = db_manager.read_follow(guild_id, site)
    
    if current is None:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."

    if favor:
        if current: 
            return "해당 웹사이트는 이미 '공지 받기' 상태입니다."
        else:
            db_manager.update_follow(guild_id, site, favor)
            return "이제부터 해당 웹사이트의 공지를 받습니다."
    else:
        if current:
            db_manager.update_follow(guild_id, site, favor)
            return "이제부터 해당 웹사이트의 공지를 받지 않습니다."
        else:
            return "해당 웹사이트는 이미 '공지 받지 않기' 상태입니다."
        

def get_following(guild_id:int)->str:
    followlist = db_manager.read_all_follow(guild_id)
    msg = "공지 팔로우 현황입니다.\n\n"
    for site in site_list:
        msg += (f"{site} : {'O' if followlist[site] else 'X'}\n")
    return msg

def set_channel(guild_id:int, channel_id:int)->str:
    current = db_manager.read_channel_id(guild_id)

    if current is None:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."
    
    if current != channel_id:
        msg = db_manager.update_channel_id(guild_id, channel_id)
        return msg
    else:
        return "기존의 채널과 동일한 채널의 ID 입니다."

# 특정 사이트에서의 공지를 전달받길 원하는 guild들의 channel_id 반환
def get_follower(site:str)->list[int]:
    return db_manager.read_channel_ids_by_site(site)