from __future__ import annotations

import logging
from datetime import date
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from database.repositories import UserRepo
from utils.i18n import t

logger = logging.getLogger(__name__)


class UserMiddleware(BaseMiddleware):
    """
    Auto-registers users on first interaction and updates last_active.
    Logs daily activity for DAU tracking.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")

        if user and "session" in data:
            try:
                repo = UserRepo(data["session"])
                db_user = await repo.get_or_create(
                    user_id=user.id,
                    username=user.username,
                    full_name=user.full_name,
                )
                await repo.log_daily_activity(user.id)
                data["db_user"] = db_user
                data["lang"] = db_user.language
            except Exception as e:
                logger.error(f"UserMiddleware error: {e}", exc_info=True)

        return await handler(event, data)
