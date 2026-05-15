from __future__ import annotations

import logging
from typing import Optional, Sequence

from aiogram import Bot
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import MovieRepo, SearchLogRepo, UserRepo
from database.models import Movie
from utils.redis_client import cache_movie, get_cached_movie, invalidate_movie_cache

logger = logging.getLogger(__name__)


# ─── Channel Upload ───────────────────────────────────────────────────────────

async def upload_movie_to_storage(
    bot: Bot,
    source_message: Message,
    caption: Optional[str] = None,
) -> tuple[str, int]:
    """
    Forward/copy a video from admin's message to the private storage channel.

    Returns:
        (file_id, storage_message_id)
    """
    storage_id = settings.STORAGE_CHANNEL_ID

    # Copy (not forward) so it arrives clean without forward attribution
    sent_msg_id = await bot.copy_message(
        chat_id=storage_id,
        from_chat_id=source_message.chat.id,
        message_id=source_message.message_id,
        caption=caption,
    )

    # Extract file_id from the admin's original message
    video = source_message.video or source_message.document
    if not video:
        raise ValueError("Source message contains no video/document")

    file_id = video.file_id
    storage_message_id = sent_msg_id.message_id

    logger.info(
        f"Stored movie in channel {storage_id} | "
        f"msg_id={storage_message_id} | file_id={file_id[:20]}..."
    )
    return file_id, storage_message_id


# ─── Movie CRUD ───────────────────────────────────────────────────────────────

async def create_movie(
    session: AsyncSession,
    title: str,
    unique_code: str,
    file_id: str,
    storage_message_id: Optional[int],
    description: Optional[str],
    year: Optional[int],
    genre: Optional[str],
    duration: Optional[int],
    added_by: int,
) -> Movie:
    repo = MovieRepo(session)
    movie = await repo.create(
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
    # Pre-warm cache
    await _cache_movie_obj(movie)
    return movie


async def get_movie_by_code(session: AsyncSession, code: str) -> Optional[Movie]:
    cached = await get_cached_movie(code)
    if cached:
        # Return a lightweight proxy; actual file_id is what we need
        class _M:
            def __init__(self, d):
                self.__dict__.update(d)
        return _M(cached)

    repo = MovieRepo(session)
    movie = await repo.get_by_code(code)
    if movie:
        await _cache_movie_obj(movie)
    return movie


async def search_movies(session: AsyncSession, query: str) -> Sequence[Movie]:
    repo = MovieRepo(session)
    return await repo.search_by_title(query, limit=10)


async def get_top_movies(session: AsyncSession, limit: int = 10) -> Sequence[Movie]:
    repo = MovieRepo(session)
    return await repo.top_movies(limit)


async def record_movie_view(session: AsyncSession, movie_id: int, code: str) -> None:
    repo = MovieRepo(session)
    await repo.increment_views(movie_id)
    await invalidate_movie_cache(code)  # Bust cache so view count refreshes


async def delete_movie(session: AsyncSession, code: str) -> bool:
    repo = MovieRepo(session)
    deleted = await repo.delete_by_code(code)
    if deleted:
        await invalidate_movie_cache(code)
    return deleted


async def send_movie_to_user(bot: Bot, chat_id: int, movie, lang: str = "uz") -> None:
    """Send movie to user using stored file_id (zero re-upload cost).
    
    Tries send_video first; falls back to send_document for non-streamable files.
    """
    from utils.helpers import build_movie_caption
    from keyboards.inline import movie_actions_keyboard

    caption = build_movie_caption(movie)
    kb = movie_actions_keyboard(movie.unique_code, lang)

    try:
        await bot.send_video(
            chat_id=chat_id,
            video=movie.file_id,
            caption=caption,
            parse_mode="MarkdownV2",
            reply_markup=kb,
            supports_streaming=True,
        )
    except Exception:
        # Fallback: send as document (file was stored as document, not video)
        await bot.send_document(
            chat_id=chat_id,
            document=movie.file_id,
            caption=caption,
            parse_mode="MarkdownV2",
            reply_markup=kb,
        )


# ─── Stats ────────────────────────────────────────────────────────────────────

async def get_stats(session: AsyncSession) -> dict:
    user_repo = UserRepo(session)
    movie_repo = MovieRepo(session)
    search_repo = SearchLogRepo(session)

    total_users = await user_repo.total_count()
    daily_active = await user_repo.daily_active_count()
    total_movies = await movie_repo.total_count()
    total_searches = await search_repo.total_searches()
    top_searched = await search_repo.top_searched(5)

    return {
        "total_users": total_users,
        "daily_active": daily_active,
        "total_movies": total_movies,
        "total_searches": total_searches,
        "top_searched": top_searched,
    }


# ─── Internal ─────────────────────────────────────────────────────────────────

async def _cache_movie_obj(movie) -> None:
    data = {
        "id": movie.id,
        "title": movie.title,
        "unique_code": movie.unique_code,
        "file_id": movie.file_id,
        "description": movie.description,
        "year": movie.year,
        "genre": movie.genre,
        "duration": movie.duration,
        "views": movie.views,
        "storage_message_id": movie.storage_message_id,
    }
    await cache_movie(movie.unique_code, data)
