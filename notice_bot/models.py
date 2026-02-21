from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, BigInteger, Boolean, ForeignKey


class Base(DeclarativeBase):
    pass


class Notice(Base):
    __tablename__ = "notices"
    site_url: Mapped[str] = mapped_column(String, primary_key=True)
    url: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)


class User(Base):
    __tablename__ = "users"
    guild_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    agreement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="user",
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
        ForeignKey("users.guild_id", ondelete="CASCADE"),
        primary_key=True,
    )

    site_name: Mapped[str] = mapped_column(   # ✅ 컬럼 이름 변경(충돌 방지)
        String,
        ForeignKey("sites.site_name", ondelete="CASCADE"),
        primary_key=True,
    )

    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped["User"] = relationship("User", back_populates="subscriptions")
    site: Mapped["Site"] = relationship("Site", back_populates="subscriptions")


@dataclass
class Setting:
    discord_bot_token: str
    db_path: str
    json_path: str
    test_guild_id: int
    test_channel_id: int
    request_headers: dict[str, str]
    base_site: list[str]
    site_list: list[str] | None = None

    def set_site_list(self, sites: list[str]):
        self.site_list = sites