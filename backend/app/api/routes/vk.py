"""Optional VK community link and authenticated Callback API receiver."""
from __future__ import annotations

import hmac
import json
from datetime import timedelta

import asyncpg
from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.api.deps import AuthContext, get_auth_context, get_db, get_settings_dep
from app.config import Settings
from app.core.exceptions import APIError
from app.repositories import auth_tokens as tokens_repo
from app.repositories import users as users_repo
from app.security.tokens import hash_token
from app.services import accounts as accounts_service

router = APIRouter(tags=["vk"])


class VKLinkOut(BaseModel):
    code: str
    group_url: str
    expires_in: int


def _enabled(settings: Settings) -> None:
    if not settings.vk_active:
        raise APIError("Уведомления VK ещё не настроены.", code="vk_unavailable", status_code=503)


@router.post("/api/auth/vk/link", response_model=VKLinkOut)
async def start_link(
    ctx: AuthContext = Depends(get_auth_context),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> VKLinkOut:
    _enabled(settings)
    ttl = timedelta(minutes=30)
    code = await accounts_service.issue_token(conn, user_id=ctx.user["id"], purpose="vk_link", ttl=ttl)
    return VKLinkOut(code=code, group_url=settings.vk_group_url, expires_in=int(ttl.total_seconds()))


@router.post("/api/auth/vk/unlink")
async def unlink(ctx: AuthContext = Depends(get_auth_context), conn: asyncpg.Connection = Depends(get_db)) -> dict:
    await conn.execute("UPDATE users SET vk_id=NULL WHERE id=$1", ctx.user["id"])
    return {"message": "VK отвязан."}


@router.post("/api/webhooks/vk", response_class=PlainTextResponse)
async def callback(
    request: Request,
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> PlainTextResponse:
    _enabled(settings)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 32768:
            raise APIError("Payload too large", code="bad_callback", status_code=413)
        raw.extend(chunk)
    try:
        event = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise APIError("Invalid callback", code="bad_callback", status_code=400) from None
    if not isinstance(event, dict) or event.get("group_id") != settings.vk_group_id:
        raise APIError("Invalid callback", code="bad_callback", status_code=403)
    # VK's initial Callback API handshake has only type + group_id. The
    # confirmation string proves this endpoint belongs to the community; the
    # configured secret protects every event received after confirmation.
    if event.get("type") == "confirmation":
        return PlainTextResponse(settings.vk_confirmation_code)
    if (not isinstance(event.get("secret"), str)
            or not hmac.compare_digest(event["secret"], settings.vk_callback_secret)):
        raise APIError("Invalid callback", code="bad_callback", status_code=403)
    if event.get("type") != "message_new":
        return PlainTextResponse("ok")
    obj = event.get("object")
    message = obj.get("message") if isinstance(obj, dict) else None
    if not isinstance(message, dict):
        return PlainTextResponse("ok")
    sender, peer, text = message.get("from_id"), message.get("peer_id"), message.get("text")
    if not isinstance(sender, int) or sender <= 0 or peer != sender or not isinstance(text, str):
        return PlainTextResponse("ok")
    code = text.strip()
    if len(code) != 43:
        return PlainTextResponse("ok")
    try:
        async with conn.transaction():
            token = await tokens_repo.peek(conn, hash_token(code), "vk_link")
            if token is None:
                return PlainTextResponse("ok")
            user = await users_repo.get_by_id(conn, token["user_id"])
            if user is None or user.get("deleted_at") or user.get("is_banned"):
                return PlainTextResponse("ok")
            # Claim the destination first. A VK account may belong to only one website account.
            claimed = await conn.fetchval(
                """UPDATE users SET vk_id=$2 WHERE id=$1 AND (vk_id IS NULL OR vk_id=$2)
                   AND NOT EXISTS (SELECT 1 FROM users WHERE vk_id=$2 AND id<>$1)
                   RETURNING id""",
                user["id"], sender,
            )
            if claimed is not None:
                await tokens_repo.consume(conn, hash_token(code), "vk_link")
    except asyncpg.UniqueViolationError:
        # Two simultaneous callbacks attempted to attach the same VK account.
        pass
    return PlainTextResponse("ok")
