from __future__ import annotations

from dataclasses import dataclass, field
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, reconstructor
from sqlalchemy import String, Boolean, ForeignKey
from typing import ClassVar


class Base(DeclarativeBase):
    pass


class Notice(Base):
    __tablename__ = "notices"
    url: Mapped[str] = mapped_column(String, primary_key=True) # list_url+notice_url 합쳐서 만드므로 고유함.
    site_url: Mapped[str] = mapped_column(String, nullable=False) # 공지의 소속 확인 위한 필드.
    title: Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)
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


class Team(Base):
    """슬랙 워크스페이스. (디스코드의 Guild에 대응)

    슬랙의 워크스페이스/채널 ID는 'T01ABC', 'C01ABC' 같은 문자열이라
    디스코드 시절의 BigInteger를 그대로 쓸 수 없다.
    """
    __tablename__ = "teams"
    team_id: Mapped[str] = mapped_column(String, primary_key=True)
    channel_id: Mapped[str] = mapped_column(String, nullable=False)
    agreement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="team",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    scraps : Mapped[list["Scrap"]] = relationship(
        "Scrap",
        back_populates="team",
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

    team_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("teams.team_id", ondelete="CASCADE"),
        primary_key=True,
    )

    site_name: Mapped[str] = mapped_column(
        String,
        ForeignKey("sites.site_name", ondelete="CASCADE"),
        primary_key=True,
    )

    channel_id: Mapped[str] = mapped_column(String, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    team: Mapped["Team"] = relationship("Team", back_populates="subscriptions")
    site: Mapped["Site"] = relationship("Site", back_populates="subscriptions")


class Scrap(Base):
    __tablename__="scraps"

    team_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("teams.team_id", ondelete="CASCADE"),
        primary_key=True,
    )
    url: Mapped[str] = mapped_column(
        String,
        ForeignKey("notices.url", ondelete="CASCADE"),
        primary_key=True,
    )

    team: Mapped["Team"] = relationship("Team", back_populates="scraps")
    notice: Mapped["Notice"] = relationship("Notice", back_populates="scraps")


@dataclass
class Setting:
    # 슬랙
    slack_bot_token: str
    slack_app_token: str
    slack_command: str
    admin_team_id: str
    admin_channel_id: str

    db_path: str
    json_path: str
    request_headers: dict[str, str]
    base_site: list[str]

    # 요약 LLM (외부 API)
    llm_api_key: str
    llm_model: str
    llm_timeout: int

    # 사이버캠퍼스(로그인 필요) — 개인 계정 기반이라 DM으로만 보낸다.
    cyber_enabled: bool = False
    cyber_user_id: str = ""
    cyber_password: str = ""
    cyber_use_cnu_auth: bool = True
    cyber_list_limit: int = 20
    cyber_dm_user_ids: list[str] = field(default_factory=list)

    # 클로드 루틴이 슬랙 인박스 채널에 올려두는 요약 피드
    feed_enabled: bool = False
    feed_inbox_channel_id: str = ""
    feed_inbox_author_ids: list[str] = field(default_factory=list)
    feed_channel_ids: list[str] = field(default_factory=list)
    feed_history_limit: int = 20

    site_list: list[str] | None = None

    def set_site_list(self, sites: list[str]):
        self.site_list = sites
