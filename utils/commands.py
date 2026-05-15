from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScopeDefault

from utils.i18n import t

async def setup_bot_commands(bot: Bot) -> None:
    for lang in ["uz", "ru", "en"]:
        commands = [
            BotCommand(command="start", description=t("cmd_start_desc", lang=lang)),
            BotCommand(command="search", description=t("cmd_search_desc", lang=lang)),
            BotCommand(command="top", description=t("cmd_top_desc", lang=lang)),
            BotCommand(command="popular", description=t("cmd_popular_desc", lang=lang)),
            BotCommand(command="lang", description=t("cmd_lang_desc", lang=lang)),
        ]
        
        # Default scope for 'uz' since it's the primary language
        if lang == "uz":
            await bot.set_my_commands(commands, scope=BotCommandScopeDefault())
        
        # Set localized commands
        await bot.set_my_commands(
            commands,
            scope=BotCommandScopeDefault(),
            language_code=lang
        )
