from __future__ import annotations

import os
from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Bot ──────────────────────────────────────────────────────────────────
    BOT_TOKEN: str
    ADMIN_IDS: str = ""
    STORAGE_CHANNEL_ID: int

    # ── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Rate Limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_MESSAGES: int = 10
    RATE_LIMIT_WINDOW: int = 60

    # ── Cache TTL ─────────────────────────────────────────────────────────────
    SUBSCRIPTION_CACHE_TTL: int = 300
    MOVIE_CACHE_TTL: int = 3600
    STATS_CACHE_TTL: int = 120

    # ── Misc ──────────────────────────────────────────────────────────────────
    BOT_NAME: str = "CinemaBot"
    SUPPORT_USERNAME: str = "@support"
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @property
    def admin_ids_list(self) -> List[int]:
        if not self.ADMIN_IDS:
            return []
        return [int(x.strip()) for x in self.ADMIN_IDS.split(",") if x.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
