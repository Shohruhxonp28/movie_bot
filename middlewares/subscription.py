from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from services.subscription import check_user_subscriptions
from keyboards.inline import subscription_keyboard

logger = logging.getLogger(__name__)

# Callbacks that bypass subscription check
BYPASS_CALLBACKS = {"action:check_sub", "action:menu"}
# Commands that bypass subscription check
BYPASS_COMMANDS = {"/start"}


class SubscriptionMiddleware(BaseMiddleware):
    """
    Enforces forced-subscription before any bot interaction.
    Skips check for /start and the check_sub callback.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        bot = data.get("bot")
        if not bot:
            return await handler(event, data)

        user = None
        is_bypass = False

        if isinstance(event, Message):
            user = event.from_user
            text = event.text or ""
            if text.startswith("/start"):
                is_bypass = True

        elif isinstance(event, CallbackQuery):
            user = event.from_user
            if event.data in BYPASS_CALLBACKS:
                is_bypass = True

        if is_bypass or not user:
            return await handler(event, data)

        # Check subscription
        unsubscribed = await check_user_subscriptions(user.id, bot)
        if not unsubscribed:
            return await handler(event, data)

        # User not subscribed — block and prompt
        text = (
            "🔒 <b>Access Restricted</b>\n\n"
            "You must join the following channels to use this bot:\n\n"
        )
        for ch in unsubscribed:
            text += f"📢 <b>{ch['channel_name']}</b>\n"

        text += "\nAfter joining, press the button below to verify."

        kb = subscription_keyboard(unsubscribed)

        if isinstance(event, Message):
            await event.answer(text, reply_markup=kb, parse_mode="HTML")
        elif isinstance(event, CallbackQuery):
            await event.message.answer(text, reply_markup=kb, parse_mode="HTML")
            await event.answer("⚠️ Please join the required channels first.", show_alert=True)

        return  # Block further handling
