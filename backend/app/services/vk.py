"""Community messages through VK API. Tokens never enter URLs or logs."""
from __future__ import annotations

import hashlib
import json
from typing import Any

import httpx

from app.config import Settings


class VKDeliveryError(Exception):
    def __init__(self, code: int | None = None):
        self.code = code
        super().__init__("VK API delivery failed")


async def send_message(
    settings: Settings, vk_id: int, text: str, delivery_key: str, *, keyboard: dict[str, Any] | None = None
) -> None:
    # A stable random_id makes a transport retry idempotent at VK's end.
    random_id = int.from_bytes(hashlib.sha256(delivery_key.encode()).digest()[:4], "big") & 0x7fffffff
    payload: dict[str, Any] = {
        "access_token": settings.vk_group_token,
        "v": "5.199",
        "user_id": vk_id,
        "random_id": random_id or 1,
        "message": text,
    }
    # VK renders this as a human-readable action rather than exposing a
    # mutable deep-link URL in the message body.
    if keyboard is not None:
        payload["keyboard"] = json.dumps(keyboard, ensure_ascii=False, separators=(",", ":"))
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            "https://api.vk.com/method/messages.send",
            data=payload,
        )
        response.raise_for_status()
        data = response.json()
    if "error" in data:
        raise VKDeliveryError(data["error"].get("error_code"))
    if "response" not in data:
        raise VKDeliveryError()
