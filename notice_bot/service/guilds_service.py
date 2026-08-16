from data import db_manager
from config import settings

def add_guild(guild_id:int,channel_id:int)->str:
    return db_manager.create_guild(guild_id,channel_id)


def erase_guild(guild_id:int):
    db_manager.delete_guild(guild_id)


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
    

def get_following(guild_id:int)->str:
    guild = db_manager.read_guild(guild_id)
    if not guild: return "등록된 유저가 아닙니다.\n'''!등록'''\n으로 등록해주세요."

    subscriptions=db_manager.get_sites_by_subscriber(guild_id)
    if not subscriptions : return "(오류) 구독 현황을 찾을 수 없습니다."

    msg = (
        f"**사용자 정보**\n\n"
        f"**서버 아이디** : {guild.guild_id}\n"
        f"**채널 아이디** : {guild.channel_id}\n"
        f"**공지 수신 여부** : {guild.agreement}\n\n"
    )

    for subscription in subscriptions:
        msg += (
            f"**{subscription.site_name}**"
            f"\n- 수신 채널 ID : {subscription.channel_id}"
            f"\n- 수신 여부 : {subscription.enabled}\n\n"
        )

    return msg

# GUI(임베드)에서 쓰기 위해 구독 현황을 구조화된 형태로 반환
def get_status(guild_id:int)->dict|None:
    guild = db_manager.read_guild(guild_id)
    if not guild: return None

    subscriptions = db_manager.get_sites_by_subscriber(guild_id)

    return {
        "guild_id": guild.guild_id,
        "channel_id": guild.channel_id,
        "agreement": guild.agreement,
        "subscriptions": [
            {
                "site_name": s.site_name,
                "channel_id": s.channel_id,
                "enabled": s.enabled,
            }
            for s in subscriptions
        ],
    }


def set_base_channel(guild_id:int, channel_id:int)->str:
    current = db_manager.read_base_channel(guild_id)

    if current is None:
        return "등록된 유저가 아닙니다. 먼저 /등록 같은 명령으로 등록해 주세요."
    
    if current != channel_id:
        msg = db_manager.change_base_channel(guild_id, channel_id)
        return msg
    else:
        return "기존의 채널과 동일한 채널의 ID 입니다."
