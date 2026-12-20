"""Data access for player_profiles and coach_profiles. All queries are parameterized."""
from __future__ import annotations

from typing import Any
from uuid import UUID

import asyncpg

# The avatar id a public profile may show: nothing, if a moderator hid the file.
_VISIBLE_AVATAR = "(SELECT hf.id FROM files hf WHERE hf.id = u.avatar_file_id AND hf.hidden_at IS NULL)"

_PLAYER_FIELDS = (
    "user_id, full_name, age, height_cm, weight_kg, sport, position, "
    "level, goals, load_restrictions, created_at, updated_at"
)
_COACH_FIELDS = (
    "user_id, full_name, sport, experience_years, specialization, "
    "description, target_audience, training_goals, training_locations, first_session, is_pro, created_at, updated_at"
)


async def get_player_profile(conn: asyncpg.Connection, user_id: UUID) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        f"SELECT {_PLAYER_FIELDS} FROM player_profiles WHERE user_id = $1", user_id
    )
    return dict(row) if row else None


async def get_public_player_profile(conn: asyncpg.Connection, user_id: UUID) -> dict[str, Any] | None:
    """Like get_player_profile, but joins in avatar_file_id/photo_url —
    needed when a coach with a booking relationship (not necessarily a
    shared team) views the athlete's profile."""
    row = await conn.fetchrow(
        f"""
        SELECT pp.user_id, pp.full_name, pp.age, pp.height_cm, pp.weight_kg, pp.sport, pp.position,
               pp.level, pp.goals, pp.load_restrictions, {_VISIBLE_AVATAR} AS avatar_file_id, u.photo_url
        FROM player_profiles pp
        JOIN users u ON u.id = pp.user_id
        WHERE pp.user_id = $1
        """,
        user_id,
    )
    return dict(row) if row else None


async def get_coach_profile(conn: asyncpg.Connection, user_id: UUID) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        f"SELECT {_COACH_FIELDS} FROM coach_profiles WHERE user_id = $1", user_id
    )
    return dict(row) if row else None


async def get_public_coach_profile(conn: asyncpg.Connection, user_id: UUID) -> dict[str, Any] | None:
    """Like get_coach_profile, but joins in the fields a viewer other than
    the coach themself needs (their avatar and Telegram photo — get_coach_
    profile is "my own profile" only and has neither)."""
    row = await conn.fetchrow(
        f"""
        SELECT cp.user_id, cp.full_name, cp.sport, cp.experience_years, cp.specialization, cp.description, cp.target_audience, cp.training_goals, cp.training_locations, cp.first_session, cp.is_pro,
               {_VISIBLE_AVATAR} AS avatar_file_id, u.photo_url
        FROM coach_profiles cp
        JOIN users u ON u.id = cp.user_id
        WHERE cp.user_id = $1
        """,
        user_id,
    )
    return dict(row) if row else None


async def set_coach_pro(conn: asyncpg.Connection, user_id: UUID, is_pro: bool) -> bool | None:
    """Sets the Pro status; returns what it was before, or None when the user has no trainer profile."""
    row = await conn.fetchrow(
        "UPDATE coach_profiles cp SET is_pro = $2 FROM (SELECT is_pro FROM coach_profiles WHERE user_id = $1 FOR UPDATE) old "
        "WHERE cp.user_id = $1 RETURNING old.is_pro AS was_pro",
        user_id, is_pro,
    )
    return None if row is None else row["was_pro"]


async def upsert_player_profile(
    conn: asyncpg.Connection,
    user_id: UUID,
    *,
    full_name: str,
    age: int | None,
    height_cm: int | None,
    weight_kg: float | None,
    sport: str,
    position: str | None,
    level: str | None,
    goals: str | None,
    load_restrictions: str | None,
) -> dict[str, Any]:
    row = await conn.fetchrow(
        f"""
        INSERT INTO player_profiles (
            user_id, full_name, age, height_cm, weight_kg, sport, position,
            level, goals, load_restrictions
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        ON CONFLICT (user_id) DO UPDATE SET
            full_name = EXCLUDED.full_name,
            age = EXCLUDED.age,
            height_cm = EXCLUDED.height_cm,
            weight_kg = EXCLUDED.weight_kg,
            sport = EXCLUDED.sport,
            position = EXCLUDED.position,
            level = EXCLUDED.level,
            goals = EXCLUDED.goals,
            load_restrictions = EXCLUDED.load_restrictions
        RETURNING {_PLAYER_FIELDS}
        """,
        user_id,
        full_name,
        age,
        height_cm,
        weight_kg,
        sport,
        position,
        level,
        goals,
        load_restrictions,
    )
    return dict(row)


async def upsert_coach_profile(
    conn: asyncpg.Connection,
    user_id: UUID,
    *,
    full_name: str,
    sport: str,
    experience_years: int | None,
    specialization: str | None,
    description: str | None,
    target_audience: str | None = None,
    training_goals: str | None = None,
    training_locations: str | None = None,
    first_session: str | None = None,
) -> dict[str, Any]:
    row = await conn.fetchrow(
        f"""
        INSERT INTO coach_profiles (
            user_id, full_name, sport, experience_years, specialization, description,
            target_audience, training_goals, training_locations, first_session
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        ON CONFLICT (user_id) DO UPDATE SET
            full_name = EXCLUDED.full_name,
            sport = EXCLUDED.sport,
            experience_years = EXCLUDED.experience_years,
            specialization = EXCLUDED.specialization,
            description = EXCLUDED.description,
            target_audience = EXCLUDED.target_audience,
            training_goals = EXCLUDED.training_goals,
            training_locations = EXCLUDED.training_locations,
            first_session = EXCLUDED.first_session
        RETURNING {_COACH_FIELDS}
        """,
        user_id,
        full_name,
        sport,
        experience_years,
        specialization,
        description,
        target_audience,
        training_goals,
        training_locations,
        first_session,
    )
    return dict(row)
