from __future__ import annotations

import logging
from typing import Any

from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from keyboards.inline import main_menu_keyboard, subscription_keyboard, language_keyboard
from services.subscription import check_user_subscriptions, is_user_subscribed
from utils.redis_client import invalidate_subscription_cache
from database.repositories import UserRepo
from utils.i18n import t

logger = logging.getLogger(__name__)
router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    bot = message.bot
    user = message.from_user

    # Check subscription on /start too
    unsubscribed = await check_user_subscriptions(user.id, bot)
    if unsubscribed:
        text = t("sub_required", lang)
        for ch in unsubscribed:
            text += f"📢 <b>{ch['channel_name']}</b>\n"
        text += t("after_sub", lang)
        await message.answer(text, reply_markup=subscription_keyboard(unsubscribed, lang), parse_mode="HTML")
        return

    bot_info = await bot.get_me()
    text = t("start_text", lang, bot_name=bot_info.first_name)
    await message.answer(text, reply_markup=main_menu_keyboard(lang), parse_mode="HTML")


@router.message(Command("lang", "language"))
async def cmd_lang(message: Message, state: FSMContext, lang: str) -> None:
    await message.answer(t("lang_prompt", lang), reply_markup=language_keyboard())


@router.callback_query(F.data == "action:change_lang")
async def action_change_lang(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await callback.message.edit_text(t("lang_prompt", lang), reply_markup=language_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("action:set_lang:"))
async def set_lang_callback(callback: CallbackQuery, session: Any) -> None:
    new_lang = callback.data.split(":")[-1]
    repo = UserRepo(session)
    await repo.update_language(callback.from_user.id, new_lang)
    
    # Send a confirmation in the NEW language
    new_text = t("lang_changed", new_lang)
    await callback.answer(new_text, show_alert=True)
    
    # Go back to start text in new language
    bot_info = await callback.bot.get_me()
    start_msg = t("start_text", new_lang, bot_name=bot_info.first_name)
    if callback.message.text:
        await callback.message.edit_text(start_msg, reply_markup=main_menu_keyboard(new_lang), parse_mode="HTML")
    else:
        await callback.message.answer(start_msg, reply_markup=main_menu_keyboard(new_lang), parse_mode="HTML")
        await callback.message.delete()


@router.callback_query(F.data == "action:check_sub")
async def check_subscription_callback(callback: CallbackQuery, lang: str) -> None:
    user = callback.from_user
    bot = callback.bot

    # Invalidate cache so we re-check live
    await invalidate_subscription_cache(user.id)

    unsubscribed = await check_user_subscriptions(user.id, bot)
    if unsubscribed:
        await callback.answer(t("sub_failed", lang), show_alert=True)
        return

    await callback.answer(t("sub_success", lang), show_alert=True)
    await callback.message.delete()

    bot_info = await bot.get_me()
    text = t("start_text", lang, bot_name=bot_info.first_name)
    await callback.message.answer(text, reply_markup=main_menu_keyboard(lang), parse_mode="HTML")


@router.callback_query(F.data == "action:menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    bot_info = await callback.bot.get_me()
    text = t("start_text", lang, bot_name=bot_info.first_name)
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard(lang), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "action:cancel")
async def cancel_action(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    await callback.answer(t("cancelled", lang))
    await callback.message.delete()
