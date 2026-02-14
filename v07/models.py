from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String
from dataclasses import dataclass

@dataclass(frozen=True)
class Setting:
    discord_bot_token:str
    db_path:str
    guild_id:str
    request_headers:dict[str]

@dataclass(frozen=True)
class Site:
    site:str
    url:str
    list_key:str
    content_key:str
    channel_id:int

class Base(DeclarativeBase):
    pass

class Notice(Base):
    __tablename__ = "notices"
    site : Mapped[str] = mapped_column(String, primary_key=True)
    url : Mapped[str] = mapped_column(String, primary_key=True)
    title : Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)