from data import db_manager


def subscribe(team_id: str, site_name: str, enabled: bool) -> str:
    site_list = db_manager.read_all_site_name()
    if site_name not in site_list:
        return "잘못된 웹사이트 명입니다."

    if not db_manager.read_subscription(team_id, site_name):
        return "등록된 워크스페이스가 아닙니다. 패널의 '워크스페이스 등록'을 먼저 눌러주세요."

    return db_manager.subscribe(team_id, site_name, enabled)


def apply_selection(team_id: str, selected: list[str]) -> str:
    """고른 사이트만 켜고 나머지는 끈다. (멀티 셀렉트 한 번으로 전체 반영)"""
    site_list = db_manager.read_all_site_name()
    if not db_manager.read_team(team_id):
        return "등록된 워크스페이스가 아닙니다. 패널의 '워크스페이스 등록'을 먼저 눌러주세요."

    chosen = set(selected)
    for site_name in site_list:
        db_manager.subscribe(team_id, site_name, site_name in chosen)

    if not chosen:
        return "모든 사이트의 공지를 받지 않도록 설정했습니다."
    return "구독 설정을 저장했습니다: " + ", ".join(sorted(chosen))


def set_channel(team_id: str, site_name: str, channel_id: str) -> str:
    site_list = db_manager.read_all_site_name()
    if site_name not in site_list:
        return "잘못된 웹사이트 명입니다."

    return db_manager.set_channel(team_id, site_name, channel_id)


# 특정 사이트에서의 공지를 전달받길 원하는 워크스페이스들의 channel_id 반환
def get_followers(site_name: str) -> list[str]:
    subscriptions = db_manager.get_subscribers_by_site(site_name)
    return [x.channel_id for x in subscriptions]
