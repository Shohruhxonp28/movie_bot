from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils.i18n import t


def main_menu_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=t("search_movie", lang), callback_data="action:search"),
        InlineKeyboardButton(text=t("top_10", lang), callback_data="action:top10"),
    )
    builder.row(
        InlineKeyboardButton(text=t("most_viewed", lang), callback_data="action:most_viewed"),
    )
    builder.row(
        InlineKeyboardButton(text=t("change_lang", lang), callback_data="action:change_lang"),
    )
    return builder.as_markup()


def subscription_keyboard(channels: list[dict], lang: str = "uz") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for ch in channels:
        builder.row(
            InlineKeyboardButton(
                text=f"📢 {ch['channel_name']}",
                url=ch["invite_link"],
            )
        )
    builder.row(
        InlineKeyboardButton(text=t("ive_joined", lang), callback_data="action:check_sub")
    )
    return builder.as_markup()


def movie_actions_keyboard(code: str, lang: str = "uz") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=t("search_another", lang), callback_data="action:search"),
        InlineKeyboardButton(text=t("top_10", lang), callback_data="action:top10"),
    )
    return builder.as_markup()


def search_results_keyboard(movies: list, lang: str = "uz") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for movie in movies:
        builder.row(
            InlineKeyboardButton(
                text=f"🎬 {movie.title[:40]}",
                callback_data=f"movie:{movie.unique_code}",
            )
        )
    builder.row(
        InlineKeyboardButton(text=t("menu_home", lang), callback_data="action:menu"),
    )
    return builder.as_markup()


def cancel_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("cancel", lang), callback_data="action:cancel"))
    return builder.as_markup()


def admin_panel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🎬 Add Movie", callback_data="admin:add_movie"),
        InlineKeyboardButton(text="🗑 Delete Movie", callback_data="admin:del_movie"),
    )
    builder.row(
        InlineKeyboardButton(text="📢 Add Channel", callback_data="admin:add_channel"),
        InlineKeyboardButton(text="➖ Remove Channel", callback_data="admin:rm_channel"),
    )
    builder.row(
        InlineKeyboardButton(text="📊 Statistics", callback_data="admin:stats"),
    )
    return builder.as_markup()


def confirm_keyboard(action: str, item_id: str, lang: str = "uz") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Confirm", callback_data=f"confirm:{action}:{item_id}"),
        InlineKeyboardButton(text=t("cancel", lang), callback_data="action:cancel"),
    )
    return builder.as_markup()


def language_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🇺🇿 O'zbek tili", callback_data="action:set_lang:uz"),
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data="action:set_lang:ru"),
    )
    builder.row(
        InlineKeyboardButton(text="🇺🇸 English", callback_data="action:set_lang:en"),
    )
    return builder.as_markup()
