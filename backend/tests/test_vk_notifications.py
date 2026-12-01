from __future__ import annotations

import json
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from starlette.requests import Request

from app.api.routes import vk as vk_routes
from app.config import Settings
from app.security.tokens import hash_token
from app.services import background
from app.services.vk import VKDeliveryError, send_message


def configured() -> Settings:
    return Settings(_env_file=None, VK_ENABLED=True, VK_GROUP_ID=123,
                    VK_GROUP_URL="https://vk.com/club123", VK_GROUP_TOKEN="test-token",
                    VK_CALLBACK_SECRET="secret-123", VK_CONFIRMATION_CODE="confirm-123")


def request(payload: dict) -> Request:
    raw = json.dumps(payload).encode()

    async def receive():
        return {"type": "http.request", "body": raw, "more_body": False}

    return Request({"type": "http", "method": "POST", "path": "/api/webhooks/vk", "headers": []}, receive)


@pytest.mark.asyncio
async def test_callback_checks_secret_and_links_only_private_sender(monkeypatch) -> None:
    settings = configured()
    code = "x" * 43
    user_id = uuid4()
    seen = []

    class Conn:
        @asynccontextmanager
        async def transaction(self):
            yield

        async def fetchval(self, sql, *args):
            seen.append(("claim", args))
            return user_id

    async def peek(conn, token_hash, purpose):
        assert token_hash == hash_token(code) and purpose == "vk_link"
        return {"user_id": user_id}

    async def user(conn, uid):
        return {"id": uid, "deleted_at": None, "is_banned": False}

    async def consume(conn, token_hash, purpose):
        seen.append(("consume", purpose))

    monkeypatch.setattr(vk_routes.tokens_repo, "peek", peek)
    monkeypatch.setattr(vk_routes.tokens_repo, "consume", consume)
    monkeypatch.setattr(vk_routes.users_repo, "get_by_id", user)
    base = {"group_id": 123, "secret": "secret-123"}
    response = await vk_routes.callback(request({"group_id": 123, "type": "confirmation"}), Conn(), settings)
    assert response.body == b"confirm-123"
    with pytest.raises(Exception) as error:
        await vk_routes.callback(request({"group_id": 999, "type": "confirmation"}), Conn(), settings)
    assert error.value.status_code == 403
    with pytest.raises(Exception) as too_large:
        await vk_routes.callback(request({**base, "type": "message_new", "padding": "x" * 33000}), Conn(), settings)
    assert too_large.value.status_code == 413
    response = await vk_routes.callback(request({**base, "type": "message_new", "object": {
        "message": {"from_id": 42, "peer_id": 100, "text": code}}}), Conn(), settings)
    assert response.body == b"ok" and not seen
    response = await vk_routes.callback(request({**base, "type": "message_new", "object": {
        "message": {"from_id": 42, "peer_id": 42, "text": code}}}), Conn(), settings)
    assert response.body == b"ok"
    assert seen == [("claim", (user_id, 42)), ("consume", "vk_link")]


@pytest.mark.asyncio
async def test_vk_send_uses_stable_random_id_and_keeps_token_out_of_url(monkeypatch) -> None:
    calls = []

    class Client:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, data):
            calls.append((url, data))
            return httpx.Response(200, json={"response": 1}, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.services.vk.httpx.AsyncClient", Client)
    await send_message(configured(), 42, "hello", "delivery-one")
    await send_message(configured(), 42, "hello", "delivery-one")
    assert calls[0][0] == "https://api.vk.com/method/messages.send"
    assert calls[0][1]["random_id"] == calls[1][1]["random_id"]
    assert "test-token" not in calls[0][0]


@pytest.mark.asyncio
async def test_vk_deep_link_is_a_named_button_not_a_raw_url(monkeypatch) -> None:
    notification_id = uuid4()
    entity_id = uuid4()
    delivery = {
        "notification_id": notification_id, "attempts": 0, "user_id": uuid4(),
        "category": "booking_requested", "title": "Новая заявка", "body": "Алексей хочет потренироваться",
        "entity_id": entity_id, "vk_id": 42, "deleted_at": None, "is_banned": False,
    }
    sent: list[dict] = []

    async def due(conn):
        return [delivery]

    async def enabled(conn, uid, category):
        return True

    async def send(settings, vk_id, text, delivery_key, *, keyboard=None):
        sent.append({"text": text, "keyboard": keyboard})

    async def marked(*args):
        pass

    monkeypatch.setattr(background.vk_repo, "list_due", due)
    monkeypatch.setattr(background.notifications_repo, "is_enabled", enabled)
    monkeypatch.setattr(background, "send_vk_message", send)
    monkeypatch.setattr(background.vk_repo, "mark_sent", marked)
    settings = configured().model_copy(update={"app_base_url": "https://sportarenaglobal.ru"})

    await background.send_due_vk_notifications(None, settings)

    assert "https://" not in sent[0]["text"]
    action = sent[0]["keyboard"]["buttons"][0][0]["action"]
    assert action["type"] == "open_link"
    assert action["label"] == "Открыть заявку"
    assert action["link"] == f"https://sportarenaglobal.ru/?open=booking_requested&id={entity_id}"


@pytest.mark.asyncio
async def test_vk_retry_does_not_repeat_telegram_or_bell(monkeypatch) -> None:
    notification_id = uuid4()
    user_id = uuid4()
    delivery = {"notification_id": notification_id, "attempts": 0, "user_id": user_id,
                "category": "booking_requested", "title": "Запись", "body": "Игрок записался",
                "entity_id": uuid4(), "vk_id": 42, "deleted_at": None, "is_banned": False}
    events = []

    async def due(conn):
        return [delivery]

    async def enabled(conn, uid, category):
        return True

    async def failing_send(*args, **kwargs):
        raise VKDeliveryError(6)

    async def retry(conn, uid, next_at, error):
        events.append((uid, error))

    monkeypatch.setattr(background.vk_repo, "list_due", due)
    monkeypatch.setattr(background.notifications_repo, "is_enabled", enabled)
    monkeypatch.setattr(background, "send_vk_message", failing_send)
    monkeypatch.setattr(background.vk_repo, "mark_retry", retry)
    await background.send_due_vk_notifications(None, configured())
    assert events == [(notification_id, "VK_6")]


@pytest.mark.asyncio
async def test_vk_is_queued_once_even_when_telegram_is_off(monkeypatch) -> None:
    notification_id = uuid4()
    user_id = uuid4()
    notification = {"id": notification_id, "user_id": user_id, "category": "booking_requested",
                    "attempts": 0, "title": "Запись", "body": "Игрок записался", "entity_id": uuid4()}
    events = []

    async def due(conn):
        return [notification]

    async def enabled(conn, uid, category):
        return True

    async def user(conn, uid):
        return {"telegram_id": None, "vk_id": 42, "deleted_at": None}

    async def record(conn, uid):
        events.append(uid)

    async def noop(*args):
        pass

    monkeypatch.setattr(background.notifications_repo, "list_due", due)
    monkeypatch.setattr(background.notifications_repo, "is_enabled", enabled)
    monkeypatch.setattr(background.users_repo, "get_by_id", user)
    monkeypatch.setattr(background.vk_repo, "enqueue", record)
    monkeypatch.setattr(background.notifications_repo, "mark_sent", record)
    monkeypatch.setattr(background, "_email_copy", noop)
    monkeypatch.setattr(background.push_service, "push_notification", noop)
    await background.send_due_notifications(None, None, configured())
    assert events == [notification_id, notification_id]
