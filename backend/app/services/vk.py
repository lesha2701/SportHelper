"""Community messages through VK API. Tokens never enter URLs or logs."""
from __future__ import annotations

import hashlib

import httpx

from app.config import Settings


class VKDeliveryError(Exception):
    def __init__(self, code: int | None = None):
        self.code = code
        super().__init__("VK API delivery failed")


async def send_message(settings: Settings, vk_id: int, text: str, delivery_key: str) -> None:
    # A stable random_id makes a transport retry idempotent at VK's end.
    random_id = int.from_bytes(hashlib.sha256(delivery_key.encode()).digest()[:4], "big") & 0x7fffffff
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            "https://api.vk.com/method/messages.send",
            data={"access_token": settings.vk_group_token, "v": "5.199", "user_id": vk_id,
                  "random_id": random_id or 1, "message": text},
        )
        response.raise_for_status()
        data = response.json()
    if "error" in data:
        raise VKDeliveryError(data["error"].get("error_code"))
    if "response" not in data:
        raise VKDeliveryError()
