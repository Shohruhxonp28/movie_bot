from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import List, Optional, Sequence

from sqlalchemy import func, select, update, delete, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .models import User, Movie, RequiredChannel, SearchLog, DailyActivity

logger = logging.getLogger(__name__)


# ─── User Repository ─────────────────────────────────────────────────────────

class UserRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(self, user_id: int, username: Optional[str], full_name: str) -> User:
        stmt = (
            sqlite_insert(User)
            .values(id=user_id, username=username, full_name=full_name, last_active=func.now())
            .on_conflict_do_update(
                index_elements=["id"],
                set_={"username": username, "full_name": full_name, "last_active": func.now()},
            )
            .returning(User)
        )
        result = await self.session.execute(stmt)
        await self.session.commit()
        return result.scalar_one()

    async def get_by_id(self, user_id: int) -> Optional[User]:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def is_banned(self, user_id: int) -> bool:
        result = await self.session.execute(
            select(User.is_banned).where(User.id == user_id)
        )
        val = result.scalar_one_or_none()
        return bool(val)

    async def total_count(self) -> int:
        result = await self.session.execute(select(func.count(User.id)))
        return result.scalar_one()

    async def daily_active_count(self, for_date: Optional[date] = None) -> int:
        target = for_date or date.today()
        result = await self.session.execute(
            select(func.count(DailyActivity.id)).where(DailyActivity.activity_date == target)
        )
        return result.scalar_one()

    async def log_daily_activity(self, user_id: int) -> None:
        stmt = (
            sqlite_insert(DailyActivity)
            .values(user_id=user_id, activity_date=date.today())
            .on_conflict_do_nothing(index_elements=["user_id", "activity_date"])
        )
        await self.session.execute(stmt)

    async def update_language(self, user_id: int, lang: str) -> None:
        stmt = update(User).where(User.id == user_id).values(language=lang)
        await self.session.execute(stmt)
        await self.session.commit()


# ─── Movie Repository ─────────────────────────────────────────────────────────

class MovieRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        title: str,
        unique_code: str,
        file_id: str,
        storage_message_id: Optional[int] = None,
        description: Optional[str] = None,
        year: Optional[int] = None,
        genre: Optional[str] = None,
        duration: Optional[int] = None,
        added_by: Optional[int] = None,
    ) -> Movie:
        movie = Movie(
            title=title,
            unique_code=unique_code,
            file_id=file_id,
            storage_message_id=storage_message_id,
            description=description,
            year=year,
            genre=genre,
            duration=duration,
            added_by=added_by,
        )
        self.session.add(movie)
        await self.session.flush()
        return movie

    async def get_by_code(self, code: str) -> Optional[Movie]:
        result = await self.session.execute(
            select(Movie).where(Movie.unique_code == code, Movie.is_active == True)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, movie_id: int) -> Optional[Movie]:
        result = await self.session.execute(
            select(Movie).where(Movie.id == movie_id)
        )
        return result.scalar_one_or_none()

    async def search_by_title(self, query: str, limit: int = 10) -> Sequence[Movie]:
        result = await self.session.execute(
            select(Movie)
            .where(Movie.title.ilike(f"%{query}%"), Movie.is_active == True)
            .order_by(desc(Movie.views))
            .limit(limit)
        )
        return result.scalars().all()

    async def increment_views(self, movie_id: int) -> None:
        await self.session.execute(
            update(Movie).where(Movie.id == movie_id).values(views=Movie.views + 1)
        )

    async def top_movies(self, limit: int = 10) -> Sequence[Movie]:
        result = await self.session.execute(
            select(Movie)
            .where(Movie.is_active == True)
            .order_by(desc(Movie.views))
            .limit(limit)
        )
        return result.scalars().all()

    async def most_viewed(self, limit: int = 10) -> Sequence[Movie]:
        return await self.top_movies(limit)

    async def delete_by_code(self, code: str) -> bool:
        result = await self.session.execute(
            update(Movie)
            .where(Movie.unique_code == code)
            .values(is_active=False)
            .returning(Movie.id)
        )
        return result.scalar_one_or_none() is not None

    async def total_count(self) -> int:
        result = await self.session.execute(
            select(func.count(Movie.id)).where(Movie.is_active == True)
        )
        return result.scalar_one()

    async def code_exists(self, code: str) -> bool:
        result = await self.session.execute(
            select(func.count(Movie.id)).where(Movie.unique_code == code)
        )
        return result.scalar_one() > 0


# ─── Channel Repository ───────────────────────────────────────────────────────

class ChannelRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(
        self,
        channel_id: int,
        channel_name: str,
        invite_link: str,
        added_by: int,
    ) -> RequiredChannel:
        ch = RequiredChannel(
            channel_id=channel_id,
            channel_name=channel_name,
            invite_link=invite_link,
            added_by=added_by,
        )
        self.session.add(ch)
        await self.session.flush()
        return ch

    async def remove(self, channel_id: int) -> bool:
        result = await self.session.execute(
            delete(RequiredChannel)
            .where(RequiredChannel.channel_id == channel_id)
            .returning(RequiredChannel.id)
        )
        return result.scalar_one_or_none() is not None

    async def get_all_active(self) -> Sequence[RequiredChannel]:
        result = await self.session.execute(
            select(RequiredChannel).where(RequiredChannel.is_active == True)
        )
        return result.scalars().all()

    async def exists(self, channel_id: int) -> bool:
        result = await self.session.execute(
            select(func.count(RequiredChannel.id))
            .where(RequiredChannel.channel_id == channel_id)
        )
        return result.scalar_one() > 0


# ─── Search Log Repository ────────────────────────────────────────────────────

class SearchLogRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def log(self, user_id: int, query: str, movie_id: Optional[int], found: bool) -> None:
        log = SearchLog(user_id=user_id, query=query, movie_id=movie_id, found=found)
        self.session.add(log)

    async def total_searches(self) -> int:
        result = await self.session.execute(select(func.count(SearchLog.id)))
        return result.scalar_one()

    async def top_searched(self, limit: int = 10) -> list[tuple[str, int]]:
        result = await self.session.execute(
            select(SearchLog.query, func.count(SearchLog.id).label("cnt"))
            .group_by(SearchLog.query)
            .order_by(desc("cnt"))
            .limit(limit)
        )
        return result.all()
