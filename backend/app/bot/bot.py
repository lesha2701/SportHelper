from __future__ import annotations

from urllib.parse import urlsplit

import asyncpg
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from app.bot.handlers.start import register as register_start
from app.config import Settings

# The whole menu of the bot: one command. Everything else it does is sending notifications.
BOT_COMMANDS = [BotCommand(command="start", description="Ссылка на сайт")]


def create_bot(settings: Settings) -> Bot:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured")
    proxy_url = settings.telegram_proxy_url.strip()
    if proxy_url:
        parsed = urlsplit(proxy_url)
        if (
            parsed.scheme not in {"http", "socks5"}
            or not parsed.hostname
            or not parsed.port
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            # Never echo the URL: it may contain proxy credentials.
            raise ValueError("TELEGRAM_PROXY_URL must be an http:// or socks5:// host:port URL")
    return Bot(
        token=settings.telegram_bot_token,
        session=AiohttpSession(proxy=proxy_url or None),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher(settings: Settings, pool: asyncpg.Pool) -> Dispatcher:
    """Only used by run_bot.py (the FastAPI backend builds a bare Bot for the notification loop and
    needs no Dispatcher). The pool is for /start: finding the account and linking the chat."""
    dispatcher = Dispatcher()
    dispatcher["settings"] = settings
    dispatcher["pool"] = pool
    dispatcher.include_router(register_start(settings, pool))
    return dispatcher
