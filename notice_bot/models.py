from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, BigInteger, Boolean, ForeignKey
from dataclasses import dataclass


class Base(DeclarativeBase):
    pass

class Notice(Base):
    __tablename__ = "notices"
    site : Mapped[str] = mapped_column(String, primary_key=True)
    url : Mapped[str] = mapped_column(String, primary_key=True)
    title : Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)

class User(Base):
    __tablename__ = "users"
    guild_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    agreement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="user")

class Site(Base):
    __tablename__ = "sites"
    site: Mapped[str] = mapped_column(String, primary_key=True)
    url: Mapped[str] = mapped_column(String, primary_key=True)
    list_date_key: Mapped[str] = mapped_column(String, nullable=False,default=".b-date")
    content_body_key: Mapped[str] = mapped_column(String, nullable=False,default=".fr-view")
    content_file_key: Mapped[str] = mapped_column(String, nullable=True)
    content_image_key: Mapped[str] = mapped_column(String, nullable=True)
    
    subscription: Mapped[list["Subscription"]] = relationship(
        back_populates="site")
    
class Subscription(Base):
    __tablename__ = "subscriptions"
    guild_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.guild_id",ondelete="CASCADE"),
        primary_key=True,
    )
    site: Mapped[str] = mapped_column(
        String,
        ForeignKey("sites.site",ondelete="CASCADE"),
        primary_key=True,
    )
    channel_id: Mapped[int] = mapped_column(BigInteger,nullable=False)
    subscription=Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user:Mapped[User]=relationship(back_populates="subscription")
    site:Mapped[Site]=relationship(back_populates="subscription")

@dataclass(frozen=True)
class Setting:
    discord_bot_token:str
    db_path:str
    json_path:str
    test_guild_id:int
    test_channel_id:int
    request_headers:dict[str]
    site_list:list[str]|None=None
    base_site:list[str]

    def set_site_list(self, sites:list[str]):
        self.site_list=sites