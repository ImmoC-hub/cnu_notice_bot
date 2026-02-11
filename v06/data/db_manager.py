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


