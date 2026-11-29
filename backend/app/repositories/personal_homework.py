"""Private homework linked to a marketplace booking. Every query is parameterized."""
from __future__ import annotations

from typing import Any
from uuid import UUID

import asyncpg

from app.core.exceptions import APIError


async def get_for_booking(conn: asyncpg.Connection, booking_id: UUID) -> dict[str, Any] | None:
    row = await conn.fetchrow("SELECT * FROM personal_homework WHERE booking_id = $1", booking_id)
    return dict(row) if row else None


async def get(conn: asyncpg.Connection, homework_id: UUID) -> dict[str, Any] | None:
    row = await conn.fetchrow("SELECT * FROM personal_homework WHERE id = $1", homework_id)
    return dict(row) if row else None


async def exercises(conn: asyncpg.Connection, homework_id: UUID) -> list[dict[str, Any]]:
    rows = await conn.fetch(
        """SELECT he.exercise_id, he.name, he.sets, he.reps, he.duration_seconds, he.rest_seconds,
                  e.description, e.technique, e.common_mistakes, e.warnings, e.photo_file_id, e.video_file_id
           FROM personal_homework_exercises he JOIN exercises e ON e.id = he.exercise_id
           WHERE he.homework_id = $1 ORDER BY he.order_index""",
        homework_id,
    )
    return [dict(row) for row in rows]


async def create(
    conn: asyncpg.Connection, *, booking_id: UUID, title: str, instructions: str | None,
    due_at: Any, exercise_ids: list[UUID], coach_id: UUID,
) -> dict[str, Any]:
    row = await conn.fetchrow(
        "INSERT INTO personal_homework (booking_id, title, instructions, due_at) VALUES ($1, $2, $3, $4) RETURNING *",
        booking_id, title, instructions, due_at,
    )
    for index, exercise_id in enumerate(exercise_ids):
        result = await conn.execute(
            """INSERT INTO personal_homework_exercises
                   (homework_id, exercise_id, order_index, name, sets, reps, duration_seconds, rest_seconds)
               SELECT $1, id, $2, name, sets, reps, duration_seconds, rest_seconds
               FROM exercises WHERE id = $3 AND owner_id = $4 AND deleted_at IS NULL""",
            row["id"], index, exercise_id, coach_id,
        )
        if result != "INSERT 0 1":
            raise APIError("упражнение больше недоступно", code="exercise_unavailable", status_code=409)
    return dict(row)


async def submit(conn: asyncpg.Connection, homework_id: UUID, report: str) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        """UPDATE personal_homework SET athlete_report = $2, status = 'submitted',
                  submitted_at = now(), coach_feedback = NULL, reviewed_at = NULL
           WHERE id = $1 AND status IN ('assigned', 'needs_revision') RETURNING *""",
        homework_id, report,
    )
    return dict(row) if row else None


async def review(conn: asyncpg.Connection, homework_id: UUID, decision: str, feedback: str | None) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        """UPDATE personal_homework SET status = $2, coach_feedback = $3, reviewed_at = now()
           WHERE id = $1 AND status = 'submitted' RETURNING *""",
        homework_id, decision, feedback,
    )
    return dict(row) if row else None


async def athlete_can_view_exercise(conn: asyncpg.Connection, exercise_id: UUID, athlete_id: UUID) -> bool:
    """Only exercises explicitly assigned to this athlete, or in their booked session plan."""
    return bool(await conn.fetchval(
        """SELECT EXISTS (
             SELECT 1 FROM personal_homework_exercises he
             JOIN personal_homework h ON h.id = he.homework_id
             JOIN bookings b ON b.id = h.booking_id
             WHERE he.exercise_id = $1 AND b.athlete_user_id = $2 AND b.status = 'confirmed'
           ) OR EXISTS (
             SELECT 1 FROM training_plan_exercises pe
             JOIN trainings t ON t.plan_id = pe.plan_id
             JOIN bookings b ON b.training_id = t.id
             WHERE pe.exercise_id = $1 AND b.athlete_user_id = $2 AND b.status = 'confirmed'
           )""",
        exercise_id, athlete_id,
    ))
