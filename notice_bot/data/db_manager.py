from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, delete

from pathlib import Path

from models import Notice


def init_db(path:str):

    db_path = Path(path).resolve()

    global session
    
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", echo=False)
    
    session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )
    
    Notice.metadata.create_all(bind=engine)

def reset_db():
    with session() as db: 
        db.execute(delete(Notice))
        db.commit()

def get_new(list_url:str, current:list[Notice])->list[Notice]:

    current_by_title = {n.title:n for n in current}
    current_titles = set(current_by_title.keys())

    with session() as db:

        existing_titles = set(db.scalars(select(Notice.title)
                            .where(Notice.site==list_url)))
        
        to_add_titles = current_titles - existing_titles
        to_remove_titles = existing_titles - current_titles

        
        if to_remove_titles:
            db.execute(
                delete(Notice)
                .where(Notice.url.in_(to_remove_titles))
            )
        
        for new in to_add_titles:
            notice = current_by_title[new]
            db.add(
                Notice(
                    site=list_url,
                    url=notice.url,
                    title=notice.title,
                    date=notice.date
                )
            )
        
        db.commit()
    
    new_notices = [current_by_title[t] for t in to_add_titles]

    return new_notices