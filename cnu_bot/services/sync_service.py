from dataclasses import dataclass
from sqlalchemy import select, delete

from cnu_bot.crawler.cnu_notice import fetch_page1_list, NoticeItem
from cnu_bot.infra.models import Notice


@dataclass(frozen=True)
class SyncResult:
    added: list[NoticeItem]
    removed_count: int
    total_now: int


def sync_page1_notices(list_url: str, SessionLocal) -> SyncResult:
    current = fetch_page1_list(list_url)
    current_by_url = {n.url: n for n in current}
    current_urls = set(current_by_url.keys())

    with SessionLocal() as db:
        existing_urls = set(db.scalars(select(Notice.url)).all())

        to_add_urls = current_urls - existing_urls
        to_remove_urls = existing_urls - current_urls

        # 삭제
        if to_remove_urls:
            db.execute(delete(Notice).where(Notice.url.in_(to_remove_urls)))

        # 추가
        added_items: list[NoticeItem] = []
        for u in to_add_urls:
            item = current_by_url[u]
            db.add(Notice(url=item.url, title=item.title, date=item.date_iso, content=None))
            added_items.append(item)

        db.commit()

    # 새 공지는 최신순으로 보여주기 위해 date 내림차순 정렬
    added_items.sort(key=lambda x: x.date_iso, reverse=True)

    return SyncResult(
        added=added_items,
        removed_count=len(to_remove_urls),
        total_now=len(current),
    )
