from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import settings
from database import init_db, close_db
from handlers import start, movies, admin
from middlewares import (
    RateLimitMiddleware,
    DatabaseMiddleware,
    UserMiddleware,
    SubscriptionMiddleware,
)
from utils import setup_logging

from utils.commands import setup_bot_commands
from utils.i18n import load_translations

logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    """Run on bot startup."""
    load_translations()
    await setup_bot_commands(bot)
    await init_db()
    logger.info("✅ Database initialized.")

    # Verify storage channel access
    try:
        chat = await bot.get_chat(settings.STORAGE_CHANNEL_ID)
        logger.info(f"✅ Storage channel verified: {chat.title} ({chat.id})")
    except Exception as e:
        logger.error(f"❌ Cannot access storage channel {settings.STORAGE_CHANNEL_ID}: {e}")
        logger.error("Make sure the bot is an ADMIN in the storage channel!")

    me = await bot.get_me()
    logger.info(f"🤖 Bot started: @{me.username} ({me.id})")


async def on_shutdown(bot: Bot) -> None:
    """Run on bot shutdown."""
    await close_db()
    logger.info("👋 Bot shut down cleanly.")


async def main() -> None:
    setup_logging()

    # Use MemoryStorage for FSM storage
    storage = MemoryStorage()

    session = AiohttpSession(timeout=60)
    bot = Bot(
        token=settings.BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    dp = Dispatcher(storage=storage)

    # ── Register lifecycle hooks ──────────────────────────────────────────────
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # ── Register middlewares (ORDER MATTERS) ──────────────────────────────────
    # Applied to all updates
    dp.update.outer_middleware(DatabaseMiddleware())
    dp.update.outer_middleware(UserMiddleware())
    dp.update.outer_middleware(SubscriptionMiddleware())

    # Message-specific (rate limiting)
    dp.message.outer_middleware(RateLimitMiddleware())

    # ── Register routers ──────────────────────────────────────────────────────
    dp.include_router(admin.router)    # Admin first — higher priority
    dp.include_router(start.router)
    dp.include_router(movies.router)

    # ── Start polling ─────────────────────────────────────────────────────────
    logger.info("🚀 Starting polling...")
    try:
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
            drop_pending_updates=True,
            polling_timeout=20,
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
