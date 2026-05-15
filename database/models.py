from __future__ import annotations

import uuid
from datetime import datetime, date
from typing import Optional, List

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, ForeignKey,
    Integer, String, Text, UniqueConstraint, func, Date, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # Telegram user ID
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    full_name: Mapped[str] = mapped_column(String(256))
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    language: Mapped[str] = mapped_column(String(10), default="uz")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_active: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    searches: Mapped[List["SearchLog"]] = relationship("SearchLog", back_populates="user")
    activity_logs: Mapped[List["DailyActivity"]] = relationship("DailyActivity", back_populates="user")

    __table_args__ = (
        Index("ix_users_last_active", "last_active"),
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username}>"


class Movie(Base):
    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    unique_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    file_id: Mapped[str] = mapped_column(Text, nullable=False)         # Telegram file_id
    storage_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)  # msg in storage channel
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    genre: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    duration: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # seconds
    views: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    added_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)  # admin user ID
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    searches: Mapped[List["SearchLog"]] = relationship("SearchLog", back_populates="movie")

    __table_args__ = (
        Index("ix_movies_title", "title"),
        Index("ix_movies_views", "views"),
        Index("ix_movies_unique_code", "unique_code"),
    )

    def __repr__(self) -> str:
        return f"<Movie id={self.id} title={self.title} code={self.unique_code}>"


class RequiredChannel(Base):
    __tablename__ = "required_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    channel_name: Mapped[str] = mapped_column(String(256), nullable=False)
    invite_link: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    added_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"<RequiredChannel id={self.id} name={self.channel_name}>"


class SearchLog(Base):
    __tablename__ = "search_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    query: Mapped[str] = mapped_column(String(512), nullable=False)
    movie_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("movies.id"), nullable=True)
    found: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="searches")
    movie: Mapped[Optional["Movie"]] = relationship("Movie", back_populates="searches")

    __table_args__ = (
        Index("ix_search_logs_user_id", "user_id"),
        Index("ix_search_logs_created_at", "created_at"),
        Index("ix_search_logs_query", "query"),
    )


class DailyActivity(Base):
    __tablename__ = "daily_activity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    activity_date: Mapped[date] = mapped_column(Date, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="activity_logs")

    __table_args__ = (
        UniqueConstraint("user_id", "activity_date", name="uq_daily_activity"),
        Index("ix_daily_activity_date", "activity_date"),
    )
