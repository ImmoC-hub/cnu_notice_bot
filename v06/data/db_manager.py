from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, delete

from models import Notice


def init_db(path:str):
    global session
    
    engine = create_engine(f"sqlite::///{path}", echo=True)
    
    session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )
    
    Notice.metadata.create.all(bind=engine)

def get_new(site:str, current:list[Notice])->list[Notice]:

    current_by_url = {n.url:n for n in current}
    current_urls = set(current_by_url.keys())

    with session() as db:

        existing_urls = set(db.scalars(select(Notice.url))
                            .where(Notice.site==site))
        
        to_add_urls = current_urls - existing_urls
        to_remove_urls = existing_urls - current_urls

        
        if to_remove_urls:
            db.execute(
                delete(Notice)
                .where(Notice.url.in_(to_remove_urls))
            )
        
        for new in to_add_urls:
            notice = current_by_url[new]
            db.add(
                Notice(
                    site=site,
                    url=notice.url,
                    title=notice.title,
                    date=notice.date
                )
            )
        
        db.commit()
    
    new_notices = [current_by_url[u] for u in to_add_urls]

    return new_notices