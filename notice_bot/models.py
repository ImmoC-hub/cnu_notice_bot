from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship,reconstructor
from sqlalchemy import String, BigInteger, Boolean, ForeignKey
from typing import ClassVar

class Base(DeclarativeBase):
    pass


class Notice(Base):
    __tablename__ = "notices"
    url: Mapped[str] = mapped_column(String, primary_key=True) # list_url+notice_url 합쳐서 만드므로 고유함.
    site_url: Mapped[str] = mapped_column(String, nullable=False) # 공지의 소속 확인 위한 필드.
    title: Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)
    notified_claude: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    scraps : Mapped[list["Scrap"]] = relationship(
        "Scrap",
        back_populates="notice",
        cascade="all, delete-orphan",
        passive_deletes=True,
        )
    content: ClassVar[str] = ""
    images: ClassVar[list[bytes]] = []
    files: ClassVar[list[bytes]] = []
    @reconstructor
    def init_on_load(self):
        self.content = None
        self.images = None
        self.files = None

    def to_message(self)->tuple[str,list[bytes]|None]:
        
        content = self.content or ""
        if len(content) > 1800:
            content="본문이 너무 깁니다. URL을 눌러 확인해주세요."

        msg = (
                f"**제목** : {self.title}\n"
                f"**등록일** : {self.date}\n"
                f"**URL** : {self.url}\n\n"
                f"\n{content}"
        )

        return msg

class Guild(Base):
    __tablename__ = "guilds"
    guild_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    agreement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="guild",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    scraps : Mapped[list["Scrap"]] = relationship(
        "Scrap",
        back_populates="guild",
        cascade="all, delete-orphan",
        passive_deletes=True,
        )


class Site(Base):
    __tablename__ = "sites"
    site_name: Mapped[str] = mapped_column(String, primary_key=True)
    url: Mapped[str] = mapped_column(String, nullable=False)
    list_date_key: Mapped[str] = mapped_column(String, nullable=False, default=".b-date")
    content_body_key: Mapped[str] = mapped_column(String, nullable=False, default=".fr-view")
    content_file_key: Mapped[str | None] = mapped_column(String, nullable=True)
    content_image_key: Mapped[str | None] = mapped_column(String, nullable=True)
    # 목록의 링크가 href가 아니라 javascript:fn('123') 형태인 게시판을 위한 상세 URL 틀.
    # 예: "https://cnujob.cnu.ac.kr/board/view?bbsId=notice_board&subId=M010501&bbsKey={id}"
    detail_url_template: Mapped[str | None] = mapped_column(String, nullable=True)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="site",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Subscription(Base):
    __tablename__ = "subscriptions"

    guild_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("guilds.guild_id", ondelete="CASCADE"),
        primary_key=True,
    )

    site_name: Mapped[str] = mapped_column(   # ✅ 컬럼 이름 변경(충돌 방지)
        String,
        ForeignKey("sites.site_name", ondelete="CASCADE"),
        primary_key=True,
    )

    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    guild: Mapped["Guild"] = relationship("Guild", back_populates="subscriptions")
    site: Mapped["Site"] = relationship("Site", back_populates="subscriptions")

class Scrap(Base):
    __tablename__="scraps"
    
    guild_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("guilds.guild_id", ondelete="CASCADE"),
        primary_key=True,
    )
    url: Mapped[str] = mapped_column(   # ✅ 컬럼 이름 변경(충돌 방지)
        String,
        ForeignKey("notices.url", ondelete="CASCADE"),
        primary_key=True,
    )

    guild: Mapped["Guild"] = relationship("Guild", back_populates="scraps")
    notice: Mapped["Notice"] = relationship("Notice", back_populates="scraps")


class User(Base):
    __tablename__ = "users"

    user_id:Mapped[int] = mapped_column(BigInteger, primary_key=True)
    google_refresh_token:Mapped[str] = mapped_column(String,nullable=False)
    google_access_token:Mapped[str] = mapped_column(String,nullable=True)
    google_token_expiry:Mapped[str] = mapped_column(String,nullable=True)
    linked_at:Mapped[str] = mapped_column(String, nullable=False)


@dataclass
class Setting:
    discord_bot_token: str
    db_path: str
    json_path: str
    test_guild_id: int
    test_channel_id: int
    request_headers: dict[str, str]
    base_site: list[str]
    client_secret_path: str
    web_url: str
    google_scopes: list[str]
    ollama_url: str
    ollama_model: str
    ollama_timeout: int
    ollama_registration_timeout: int

    site_list: list[str] | None = None

    def set_site_list(self, sites: list[str]):
        self.site_list = sites

