"""VK delivery queue, independent of the website bell and Telegram retries."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

import asyncpg


async def enqueue(conn: asyncpg.Connection, notification_id: UUID) -> None:
    await conn.execute(
        "INSERT INTO vk_notification_deliveries (notification_id) VALUES ($1) ON CONFLICT DO NOTHING",
        notification_id,
    )


async def list_due(conn: asyncpg.Connection, limit: int = 100) -> list[dict]:
    rows = await conn.fetch(
        """SELECT d.notification_id, d.attempts, n.user_id, n.category, n.title, n.body,
                  n.entity_id, n.entity_type, u.vk_id, u.deleted_at,
                  (u.is_banned AND (u.banned_until IS NULL OR u.banned_until > now())) AS is_banned
           FROM vk_notification_deliveries d
           JOIN notifications n ON n.id = d.notification_id
           JOIN users u ON u.id = n.user_id
           WHERE d.status = 'pending' AND d.next_attempt_at <= now()
           ORDER BY d.next_attempt_at LIMIT $1""",
        limit,
    )
    return [dict(row) for row in rows]


async def mark_sent(conn: asyncpg.Connection, notification_id: UUID) -> None:
    await conn.execute(
        "UPDATE vk_notification_deliveries SET status='sent', sent_at=now(), attempts=attempts+1, last_error=NULL WHERE notification_id=$1",
        notification_id,
    )


async def mark_retry(conn: asyncpg.Connection, notification_id: UUID, next_at: datetime, error: str) -> None:
    await conn.execute(
        "UPDATE vk_notification_deliveries SET attempts=attempts+1, next_attempt_at=$2, last_error=$3 WHERE notification_id=$1",
        notification_id, next_at, error,
    )


async def mark_final(conn: asyncpg.Connection, notification_id: UUID, status: str, error: str | None = None) -> None:
    await conn.execute(
        "UPDATE vk_notification_deliveries SET status=$2, attempts=attempts+1, last_error=$3 WHERE notification_id=$1",
        notification_id, status, error,
    )
