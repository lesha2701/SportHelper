"""The Telegram bot only delivers notifications: /start (the link to the website) is the one thing it
answers, and the old admin commands (/admin, /stats, /broadcast, ...) are gone."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.types import Chat, Message, Update, User

from app.bot import bot as bot_module
from app.bot.handlers import start as start_module
from app.config import Settings


class RecordingSession(BaseSession):
    """Collects every call the bot makes to the Telegram API instead of making it."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def close(self) -> None:  # pragma: no cover - nothing to close
        return None

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, SendMessage):
            return Message(
                message_id=1, date=datetime.now(timezone.utc), chat=Chat(id=method.chat_id, type="private"), text=method.text
            )
        return True

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError


class FakePool:
    @asynccontextmanager
    async def acquire(self):
        yield object()


def _update(text: str, *, chat_type: str = "private") -> Update:
    user = User(id=42, is_bot=False, first_name="Аня")
    message = Message(
        message_id=1, date=datetime.now(timezone.utc), chat=Chat(id=42, type=chat_type), from_user=user, text=text,
        entities=[{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}] if text.startswith("/") else None,
    )
    return Update(update_id=1, message=message)


@pytest.fixture
def harness(monkeypatch):
    settings = Settings(_env_file=None, APP_BASE_URL="https://sport.example.com", TELEGRAM_BOT_TOKEN="1:abc")
    session = RecordingSession()
    bot = Bot(token="1:abc", session=session)

    async def no_user(conn, telegram_id):
        return None

    monkeypatch.setattr(start_module.users_repo, "get_by_telegram_id", no_user)
    dispatcher = bot_module.create_dispatcher(settings, FakePool())

    def feed(text: str, **kwargs) -> list[TelegramMethod]:
        asyncio.run(dispatcher.feed_update(bot, _update(text, **kwargs)))
        return session.calls

    return feed


def test_start_sends_the_link_to_the_website(harness) -> None:
    calls = harness("/start")

    assert len(calls) == 1
    assert "https://sport.example.com/register" in str(calls[0].reply_markup)


@pytest.mark.parametrize(
    "text", ["/admin", "/stats", "/broadcast hello", "/ban 1", "/users", "/help", "привет", "/start_something_else"]
)
def test_everything_else_gets_no_reply(harness, text) -> None:
    assert harness(text) == []


def test_the_bot_stays_silent_in_group_chats(harness) -> None:
    assert harness("/start", chat_type="supergroup") == []


def test_the_command_menu_contains_only_start() -> None:
    assert [c.command for c in bot_module.BOT_COMMANDS] == ["start"]


def test_proxy_is_used_by_the_shared_bot_factory(monkeypatch) -> None:
    """Both run_bot.py and the backend notification worker call create_bot."""
    proxy = "socks5://user:password@proxy.example:1080"
    configured: list[str | None] = []

    def recording_session(*, proxy):
        configured.append(proxy)
        return RecordingSession()

    monkeypatch.setattr(bot_module, "AiohttpSession", recording_session)
    bot = bot_module.create_bot(Settings(_env_file=None, TELEGRAM_BOT_TOKEN="1:abc", TELEGRAM_PROXY_URL=proxy))

    assert configured == [proxy]
    assert isinstance(bot.session, RecordingSession)


def test_bad_proxy_url_does_not_expose_credentials() -> None:
    secret = "secret-password"
    settings = Settings(_env_file=None, TELEGRAM_BOT_TOKEN="1:abc", TELEGRAM_PROXY_URL=f"https://user:{secret}@proxy.example:443")

    with pytest.raises(ValueError, match="TELEGRAM_PROXY_URL") as error:
        bot_module.create_bot(settings)

    assert secret not in str(error.value)


from tests.test_auth_postgres import pg  # noqa: E402,F401  (fixture)


def test_start_works_against_the_real_database(pg, monkeypatch) -> None:  # noqa: F811
    """The same /start the bot process serves, with a real pool and the real queries."""
    from app.database import create_pool, run_migrations

    settings = Settings(_env_file=None, DATABASE_URL=pg, APP_BASE_URL="https://sport.example.com", TELEGRAM_BOT_TOKEN="1:abc")
    session = RecordingSession()
    bot = Bot(token="1:abc", session=session)

    async def scenario():
        pool = await create_pool(settings)
        try:
            await run_migrations(pool)
            dispatcher = bot_module.create_dispatcher(settings, pool)
            await dispatcher.feed_update(bot, _update("/start"))  # nobody known yet
            async with pool.acquire() as conn:
                await conn.execute("INSERT INTO users (telegram_id, first_name) VALUES (42, 'Аня')")  # legacy, no e-mail
            await dispatcher.feed_update(bot, _update("/start"))
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE users SET email='anya@example.com', email_verified_at=now() WHERE telegram_id=42"
                )
            await dispatcher.feed_update(bot, _update("/start"))  # linked account
        finally:
            await pool.close()

    asyncio.run(scenario())

    texts = [c.text for c in session.calls]
    assert len(texts) == 3
    assert "Добро пожаловать" in texts[0]
    assert "Перенести" in str(session.calls[1].reply_markup) or "claim" in str(session.calls[1].reply_markup)
    assert "подключён" in texts[2]
