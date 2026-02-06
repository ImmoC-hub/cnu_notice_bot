from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Text


class Base(DeclarativeBase):
    pass


class Notice(Base):
    __tablename__ = "notices"

    url: Mapped[str] = mapped_column(String, primary_key=True)   # PK = URL
    title: Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)    # ISO: YYYY-MM-DD
    content: Mapped[str | None] = mapped_column(Text, nullable=True)  # 본문(표는 TSV, 링크 유지)


class ImportantNotice(Base):
    __tablename__ = "important_notices"

    url: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
