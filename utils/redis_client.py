from __future__ import annotations

import logging
import time
from typing import Any, Optional

from config import settings

logger = logging.getLogger(__name__)

# Simple in-memory cache
_cache: dict[str, dict[str, Any]] = {}

def _now() -> int:
    return int(time.time())

def _set(key: str, value: Any, ttl: Optional[int] = None) -> None:
    expiry = _now() + ttl if ttl else None
    _cache[key] = {"value": value, "expiry": expiry}

def _get(key: str) -> Optional[Any]:
    entry = _cache.get(key)
    if not entry:
        return None
    if entry["expiry"] and _now() > entry["expiry"]:
        _cache.pop(key, None)
        return None
    return entry["value"]

def _delete(key: str) -> None:
    _cache.pop(key, None)


async def get_subscription_status(user_id) -> Optional[bool]:
    val = _get(f"sub:{user_id}")
    return val == "1" if val is not None else None


async def set_subscription_status(user_id, subscribed: bool, ttl: int = None) -> None:
    _set(f"sub:{user_id}", "1" if subscribed else "0", ttl or settings.SUBSCRIPTION_CACHE_TTL)


async def invalidate_subscription_cache(user_id) -> None:
    _delete(f"sub:{user_id}")
    keys_to_delete = [k for k in _cache.keys() if k.startswith(f"sub:{user_id}:")]
    for k in keys_to_delete:
        _delete(k)


async def cache_movie(code: str, movie_data: dict, ttl: int = None) -> None:
    _set(f"movie:{code}", movie_data, ttl or settings.MOVIE_CACHE_TTL)


async def get_cached_movie(code: str) -> Optional[dict]:
    return _get(f"movie:{code}")


async def invalidate_movie_cache(code: str) -> None:
    _delete(f"movie:{code}")


async def cache_channels(channels: list[dict], ttl: int = 300) -> None:
    _set("channels:all", channels, ttl)


async def get_cached_channels() -> Optional[list[dict]]:
    return _get("channels:all")


async def invalidate_channels_cache() -> None:
    _delete("channels:all")


async def check_rate_limit(user_id: int) -> bool:
    key = f"rate:{user_id}"
    entry = _cache.get(key)
    now = _now()
    
    if not entry or (entry["expiry"] and now > entry["expiry"]):
        _set(key, 1, settings.RATE_LIMIT_WINDOW)
        return True
    
    entry["value"] += 1
    return entry["value"] <= settings.RATE_LIMIT_MESSAGES


async def set_user_state(user_id: int, state: str, ttl: int = 3600) -> None:
    _set(f"state:{user_id}", state, ttl)


async def get_user_state(user_id: int) -> Optional[str]:
    return _get(f"state:{user_id}")


async def delete_user_state(user_id: int) -> None:
    _delete(f"state:{user_id}")
