"""슬랙 워크스페이스(팀) 단위 설정 서비스. (디스코드 시절 guilds_service)"""

from data import db_manager


def add_team(team_id: str, channel_id: str) -> str:
    return db_manager.create_team(team_id, channel_id)


def erase_team(team_id: str):
    db_manager.delete_team(team_id)


def is_registered(team_id: str) -> bool:
    return db_manager.read_team(team_id) is not None


def want_message(team_id: str, agree: bool) -> str:
    current = db_manager.read_receive(team_id)

    if current is None:
        return "등록된 워크스페이스가 아닙니다. 패널의 '워크스페이스 등록'을 먼저 눌러주세요."

    if agree:
        if current:
            return "이미 '공지 받기' 상태입니다."
        db_manager.update_receive(team_id, agree)
        return "이제부터 공지를 받습니다."

    if current:
        db_manager.update_receive(team_id, agree)
        return "이제부터 공지를 받지 않습니다."
    return "이미 '공지 받지 않기' 상태입니다."


def get_status(team_id: str) -> dict | None:
    """패널/설정 보기에서 쓸 구독 현황을 구조화해서 돌려준다."""
    team = db_manager.read_team(team_id)
    if not team:
        return None

    subscriptions = db_manager.get_sites_by_subscriber(team_id)

    return {
        "team_id": team.team_id,
        "channel_id": team.channel_id,
        "agreement": team.agreement,
        "subscriptions": [
            {
                "site_name": s.site_name,
                "channel_id": s.channel_id,
                "enabled": s.enabled,
            }
            for s in subscriptions
        ],
    }


def enabled_site_names(team_id: str) -> list[str]:
    return [
        s.site_name
        for s in db_manager.get_sites_by_subscriber(team_id)
        if s.enabled
    ]


def set_base_channel(team_id: str, channel_id: str) -> str:
    current = db_manager.read_base_channel(team_id)

    if current is None:
        return "등록된 워크스페이스가 아닙니다. 패널의 '워크스페이스 등록'을 먼저 눌러주세요."

    if current == channel_id:
        return "기존과 동일한 채널입니다."

    return db_manager.change_base_channel(team_id, channel_id)
