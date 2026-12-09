"""Private admin alerts and messenger outboxes against real PostgreSQL."""
import asyncio
import re

import asyncpg
import pytest
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import SendMessage

from app.config import get_settings
from app.services import background
from tests.admin_world import ADMIN_EMAIL, add_user, set_admins, sql, sql_value, world  # noqa: F401
from tests.auth_helpers import PASSWORD, link_token, register_payload, register_request
from tests.test_auth_postgres import live_client, pg  # noqa: F401
from tests.test_coach_applications_live import _candidate, _resubmit

CATEGORY = "coach_application_admin"


def count(world):
    return sql_value(world.dsn, "SELECT count(*) FROM notifications WHERE category=$1", CATEGORY)


@pytest.mark.parametrize("mode", ["code", "link", "mobile", "set-password"])
def test_only_confirmed_coaches_alert_verified_active_admins(world, mode):
    other = add_user(world.dsn, "second-admin@example.com")
    add_user(world.dsn, "unverified-admin@example.com", verified=False)
    add_user(world.dsn, "banned-admin@example.com", banned=True)
    add_user(world.dsn, "deleted-admin@example.com", deleted=True)
    add_user(world.dsn, "ordinary@example.com")
    set_admins(world, ADMIN_EMAIL, "second-admin@example.com", "unverified-admin@example.com", "banned-admin@example.com", "deleted-admin@example.com")
    assert register_request(world.client, register_payload(role="coach")).status_code == 201
    assert count(world) == 0
    mail = world.client.outbox[-1]
    path, payload = "/api/auth/verify-email", {"token": link_token(mail), "password": PASSWORD}
    if mode == "code":
        payload.update(token=re.search(r"Код подтверждения: (\d{6})\.", mail.text).group(1), email="alice@example.com")
    elif mode == "mobile":
        world.monkeypatch.setenv("MOBILE_AUTH_ENABLED", "true")
        get_settings.cache_clear()
        path = "/api/auth/mobile/verify-email"
    elif mode == "set-password":
        path += "/set-password"
        payload.update(password="new quiet safe harbour", password_confirm="new quiet safe harbour")
    assert world.client.post(path, json=payload).status_code == 200
    assert count(world) == 2
    recipients = sql_value(world.dsn, "SELECT array_agg(user_id::text) FROM notifications WHERE category=$1", CATEGORY)
    assert set(recipients) == {str(world.admin.user_id), other}
    assert world.client.post(path, json=payload).status_code == 400
    assert count(world) == 2
    from tests.live_helpers import Browser
    Browser(world.client, "athlete@example.com", "Игрок")
    assert count(world) == 2
    body = sql_value(world.dsn, "SELECT body FROM notifications WHERE category=$1 LIMIT 1", CATEGORY)
    assert "Алиса Иванова" in body and "Теннис" in body
    assert "770373336381" not in body and "license.pdf" not in body


def test_resubmission_queues_once_per_successful_transition(world):
    candidate = _candidate(world)
    assert count(world) == 1
    app_id = candidate.ok("GET", "/api/coach-applications/mine")["id"]
    for number in range(2):
        world.admin.ok("POST", f"/api/admin/coach-applications/{app_id}/decision", json={"action": "needs_info", "note": "Дополните анкету"})
        assert _resubmit(candidate).status_code == 200
        assert count(world) == number + 2
        assert _resubmit(candidate).status_code == 409
        assert count(world) == number + 2


class CapturingBot:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    async def send_message(self, **kwargs):
        self.sent.append(kwargs)
        if self.fail:
            raise TelegramNetworkError(method=SendMessage(chat_id=42, text="test"), message="offline")


def settings():
    return get_settings().model_copy(update={
        "telegram_enabled": True, "app_base_url": "https://sportarenaglobal.ru",
        "vk_enabled": True, "vk_group_id": 123, "vk_group_url": "https://vk.com/club123",
        "vk_group_token": "test-token", "vk_callback_secret": "test-secret", "vk_confirmation_code": "test-confirm",
    })


def deliver(world, bot):
    async def run():
        conn = await asyncpg.connect(world.dsn)
        try:
            await background.send_due_notifications(conn, bot, settings())
            await background.send_due_vk_notifications(conn, settings())
        finally:
            await conn.close()
    asyncio.run(run())


def test_both_channels_link_to_review_and_telegram_retry_does_not_duplicate_vk(world):
    sql(world.dsn, "UPDATE users SET telegram_id=1234,vk_id=5678 WHERE id=$1", world.admin.user_id)
    _candidate(world)
    sent = []
    async def capture(config, vk_id, message, delivery_key, *, keyboard=None):
        sent.append((vk_id, message, keyboard))
    world.monkeypatch.setattr(background, "send_vk_message", capture)
    bot = CapturingBot(fail=True)
    deliver(world, bot)
    assert len(bot.sent) == 1 and len(sent) == 1
    assert bot.sent[0]["chat_id"] == 1234
    assert bot.sent[0]["reply_markup"].inline_keyboard[0][0].url == "https://sportarenaglobal.ru/admin/coaches"
    assert sent[0][0] == 5678
    assert sent[0][2]["buttons"][0][0]["action"]["link"] == "https://sportarenaglobal.ru/admin/coaches"
    sql(world.dsn, "UPDATE notifications SET next_attempt_at=now() WHERE category=$1", CATEGORY)
    bot.fail = False
    deliver(world, bot)
    assert len(bot.sent) == 2 and len(sent) == 1
    assert any(item["category"] == CATEGORY for item in world.admin.ok("GET", "/api/notifications"))


def test_revoked_admin_gets_no_queued_telegram_alert(world):
    sql(world.dsn, "UPDATE users SET telegram_id=1234,vk_id=5678 WHERE id=$1", world.admin.user_id)
    _candidate(world)
    set_admins(world)
    bot = CapturingBot()
    deliver(world, bot)
    assert bot.sent == []
    assert sql_value(world.dsn, "SELECT status FROM notifications WHERE category=$1", CATEGORY) == "cancelled"


def test_revoked_admin_gets_no_previously_enqueued_vk_alert(world):
    sql(world.dsn, "UPDATE users SET vk_id=5678 WHERE id=$1", world.admin.user_id)
    _candidate(world)
    sql(world.dsn, "INSERT INTO vk_notification_deliveries(notification_id) SELECT id FROM notifications WHERE category=$1", CATEGORY)
    set_admins(world)
    deliver(world, None)
    assert sql_value(world.dsn, "SELECT status FROM vk_notification_deliveries") == "cancelled"


def test_notification_failure_rolls_back_confirmation_and_leaves_token_usable(world):
    from app.repositories import notifications
    assert register_request(world.client, register_payload(role="coach")).status_code == 201
    payload = {"token": link_token(world.client.outbox[-1]), "password": PASSWORD}
    original = notifications.create_or_reschedule
    async def fail(*args, **kwargs):
        raise RuntimeError("outbox unavailable")
    world.monkeypatch.setattr(notifications, "create_or_reschedule", fail)
    with pytest.raises(RuntimeError, match="outbox unavailable"):
        world.client.post("/api/auth/verify-email", json=payload)
    assert sql_value(world.dsn, "SELECT email_verified_at FROM users WHERE email='alice@example.com'") is None
    assert count(world) == 0
    world.monkeypatch.setattr(notifications, "create_or_reschedule", original)
    assert world.client.post("/api/auth/verify-email", json=payload).status_code == 200
    assert count(world) == 1
