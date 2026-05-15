from __future__ import annotations

import logging
from typing import Any

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from database.repositories import SearchLogRepo
from handlers.states import SearchStates
from keyboards.inline import (
    cancel_keyboard,
    main_menu_keyboard,
    search_results_keyboard,
)
from services.movie_service import (
    get_movie_by_code,
    search_movies,
    get_top_movies,
    record_movie_view,
    send_movie_to_user,
)
from utils.helpers import sanitize_query, escape_md, format_views
from utils.i18n import t

logger = logging.getLogger(__name__)
router = Router(name="movies")


# ─── Search Flow ──────────────────────────────────────────────────────────────

@router.message(Command("search"))
@router.callback_query(F.data == "action:search")
async def prompt_search(update: Message | CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.set_state(SearchStates.waiting_for_query)
    text = t("search_prompt", lang)
    markup = cancel_keyboard(lang)
    
    if isinstance(update, Message):
        await update.answer(text, reply_markup=markup, parse_mode="HTML")
    else:
        await update.message.edit_text(text, reply_markup=markup, parse_mode="HTML")
        await update.answer()


@router.message(SearchStates.waiting_for_query)
async def handle_search_query(message: Message, state: FSMContext, session: AsyncSession, lang: str) -> None:
    await state.clear()
    raw_query = message.text or ""
    query = sanitize_query(raw_query)

    if not query:
        await message.answer(t("invalid_query", lang))
        return

    user_id = message.from_user.id

    # Try exact code match first
    movie = await get_movie_by_code(session, query.upper())
    if movie:
        await _deliver_movie(message, session, movie, user_id, query, lang)
        return

    # Full-text search
    results = await search_movies(session, query)
    search_repo = SearchLogRepo(session)

    if not results:
        await search_repo.log(user_id=user_id, query=query, movie_id=None, found=False)
        await message.answer(
            t("no_movies_found", lang, query=query),
            reply_markup=main_menu_keyboard(lang),
            parse_mode="HTML",
        )
        return

    if len(results) == 1:
        movie = results[0]
        await search_repo.log(user_id=user_id, query=query, movie_id=movie.id, found=True)
        await _deliver_movie(message, session, movie, user_id, query, lang)
        return

    # Multiple results — show selection keyboard
    await search_repo.log(user_id=user_id, query=query, movie_id=None, found=True)
    await message.answer(
        t("select_movie", lang, count=len(results)),
        reply_markup=search_results_keyboard(results, lang),
        parse_mode="HTML",
    )


@router.message(F.text & ~F.text.startswith("/"))
async def handle_plain_text(message: Message, state: FSMContext, session: AsyncSession, lang: str) -> None:
    """Handle plain text messages as movie searches."""
    current_state = await state.get_state()
    if current_state:
        return  # Let the FSM handle it

    raw_query = message.text or ""
    query = sanitize_query(raw_query)

    if not query:
        return

    user_id = message.from_user.id

    # Try code first
    movie = await get_movie_by_code(session, query.upper())
    if movie:
        await _deliver_movie(message, session, movie, user_id, query, lang)
        return

    # Full search
    results = await search_movies(session, query)
    search_repo = SearchLogRepo(session)

    if not results:
        await search_repo.log(user_id=user_id, query=query, movie_id=None, found=False)
        await message.answer(
            t("no_movies_found", lang, query=query),
            reply_markup=main_menu_keyboard(lang),
            parse_mode="HTML",
        )
        return

    if len(results) == 1:
        movie = results[0]
        await search_repo.log(user_id=user_id, query=query, movie_id=movie.id, found=True)
        await _deliver_movie(message, session, movie, user_id, query, lang)
        return

    await search_repo.log(user_id=user_id, query=query, movie_id=None, found=True)
    await message.answer(
        t("select_movie", lang, count=len(results)),
        reply_markup=search_results_keyboard(results, lang),
        parse_mode="HTML",
    )


# ─── Movie Delivery via Code Callback ─────────────────────────────────────────

@router.callback_query(F.data.startswith("movie:"))
async def deliver_movie_callback(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    code = callback.data.split(":", 1)[1]
    movie = await get_movie_by_code(session, code)

    if not movie:
        await callback.answer(t("movie_not_found", lang), show_alert=True)
        return

    await callback.answer(t("sending_movie", lang))
    await send_movie_to_user(callback.bot, callback.from_user.id, movie, lang)
    await record_movie_view(session, movie.id, movie.unique_code)


# ─── Top 10 ───────────────────────────────────────────────────────────────────

@router.message(Command("top"))
@router.callback_query(F.data == "action:top10")
async def show_top10(update: Message | CallbackQuery, session: AsyncSession, lang: str) -> None:
    movies = await get_top_movies(session, limit=10)

    if not movies:
        if isinstance(update, CallbackQuery):
            await update.answer(t("no_movies_yet", lang), show_alert=True)
        else:
            await update.answer(t("no_movies_yet", lang))
        return

    lines = [t("top_10_title", lang)]
    for i, m in enumerate(movies, 1):
        lines.append(f"{i}. <b>{m.title}</b> — 👁 {format_views(m.views)} {t('views', lang)}")

    text = "\n".join(lines)
    markup = search_results_keyboard(movies, lang)
    
    if isinstance(update, CallbackQuery):
        await update.message.edit_text(text, reply_markup=markup, parse_mode="HTML")
        await update.answer()
    else:
        await update.answer(text, reply_markup=markup, parse_mode="HTML")


# ─── Most Viewed ──────────────────────────────────────────────────────────────

@router.message(Command("popular"))
@router.callback_query(F.data == "action:most_viewed")
async def show_most_viewed(update: Message | CallbackQuery, session: AsyncSession, lang: str) -> None:
    movies = await get_top_movies(session, limit=10)

    if not movies:
        if isinstance(update, CallbackQuery):
            await update.answer(t("no_movies_yet", lang), show_alert=True)
        else:
            await update.answer(t("no_movies_yet", lang))
        return

    lines = [t("most_viewed_title", lang)]
    for i, m in enumerate(movies, 1):
        views_str = format_views(m.views)
        year_str = f" ({m.year})" if m.year else ""
        lines.append(f"{i}. 🎬 <b>{m.title}</b>{year_str} — 👁 {views_str} {t('views', lang)}")

    text = "\n".join(lines)
    markup = search_results_keyboard(movies, lang)

    if isinstance(update, CallbackQuery):
        await update.message.edit_text(text, reply_markup=markup, parse_mode="HTML")
        await update.answer()
    else:
        await update.answer(text, reply_markup=markup, parse_mode="HTML")


# ─── Internal Helpers ─────────────────────────────────────────────────────────

async def _deliver_movie(
    message: Message,
    session: AsyncSession,
    movie,
    user_id: int,
    query: str,
    lang: str,
) -> None:
    search_repo = SearchLogRepo(session)
    await search_repo.log(user_id=user_id, query=query, movie_id=movie.id, found=True)
    await send_movie_to_user(message.bot, message.chat.id, movie, lang)
    await record_movie_view(session, movie.id, movie.unique_code)
