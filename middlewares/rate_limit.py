from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from utils.redis_client import check_rate_limit

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseMiddleware):
    """
    Throttle users who exceed RATE_LIMIT_MESSAGES per RATE_LIMIT_WINDOW seconds.
    Silently drops excess messages.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        user = event.from_user
        if not user:
            return await handler(event, data)

        allowed = await check_rate_limit(user.id)
        if not allowed:
            logger.warning(f"Rate limited user {user.id} ({user.username})")
            try:
                await event.answer(
                    "⚠️ You're sending messages too fast. Please slow down.",
                    show_alert=False,
                )
            except Exception:
                pass
            return  # Drop the request

        return await handler(event, data)
