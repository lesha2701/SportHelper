"""Personal training rows for the athlete's private statistics overview."""
from __future__ import annotations

from uuid import UUID

import asyncpg


async def list_training_history(conn: asyncpg.Connection, user_id: UUID) -> list[dict]:
    rows = await conn.fetch(
        """
        SELECT t.training_date, t.start_time, t.duration_minutes, t.status,
               w.data AS workout_data, w.finished_at AS workout_finished_at
        FROM trainings t
        LEFT JOIN training_workouts w ON w.training_id = t.id AND w.user_id = $1
        WHERE t.created_by = $1 AND t.type = 'personal' AND t.deleted_at IS NULL
        ORDER BY t.training_date DESC, t.start_time DESC
        """,
        user_id,
    )
    return [dict(row) for row in rows]
