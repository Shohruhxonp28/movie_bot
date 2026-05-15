from __future__ import annotations

import logging
from typing import List

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest

from database import ChannelRepo, RequiredChannel
from database.session import get_session
from utils.redis_client import (
    get_subscription_status,
    set_subscription_status,
    get_cached_channels,
    cache_channels,
)

logger = logging.getLogger(__name__)


async def get_required_channels() -> List[RequiredChannel]:
    """Fetch active required channels (with Redis cache)."""
    cached = await get_cached_channels()
    if cached is not None:
        # Reconstruct lightweight objects
        class _Ch:
            def __init__(self, d):
                self.__dict__.update(d)
        return [_Ch(d) for d in cached]

    async with get_session() as session:
        repo = ChannelRepo(session)
        channels = list(await repo.get_all_active())

    # Cache serializable dicts
    data = [
        {
            "channel_id": ch.channel_id,
            "channel_name": ch.channel_name,
            "invite_link": ch.invite_link,
        }
        for ch in channels
    ]
    await cache_channels(data)
    return channels


async def check_user_subscriptions(user_id: int, bot: Bot) -> List[dict]:
    """
    Returns a list of channels the user is NOT subscribed to.
    Empty list = user is fully subscribed.
    """
    channels = await get_required_channels()
    not_subscribed = []

    for ch in channels:
        channel_id = ch.channel_id
        channel_name = ch.channel_name
        invite_link = ch.invite_link

        # Check Redis cache first
        cached = await get_subscription_status(f"{user_id}:{channel_id}")
        if cached is True:
            continue

        try:
            member = await bot.get_chat_member(chat_id=channel_id, user_id=user_id)
            is_member = member.status not in ("left", "kicked", "banned")
        except (TelegramForbiddenError, TelegramBadRequest) as e:
            logger.warning(f"Cannot check membership for channel {channel_id}: {e}")
            is_member = True  # Skip channels we can't check

        await set_subscription_status(f"{user_id}:{channel_id}", is_member)

        if not is_member:
            not_subscribed.append({
                "channel_id": channel_id,
                "channel_name": channel_name,
                "invite_link": invite_link,
            })

    return not_subscribed


async def is_user_subscribed(user_id: int, bot: Bot) -> bool:
    unsubscribed = await check_user_subscriptions(user_id, bot)
    return len(unsubscribed) == 0
