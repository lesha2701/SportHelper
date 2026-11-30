from __future__ import annotations

import asyncpg
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_db, require_admin_mfa, require_admin_write
from app.core.exceptions import ConflictError

router = APIRouter(tags=["sports"])


class SportOption(BaseModel):
    name: str
    enabled: bool


class SportsSelection(BaseModel):
    enabled: list[str] = Field(min_length=1, max_length=200)


@router.get("/api/sports", response_model=list[str])
async def enabled_sports(conn: asyncpg.Connection = Depends(get_db)) -> list[str]:
    rows = await conn.fetch("SELECT name FROM registration_sports WHERE enabled ORDER BY name")
    return [row["name"] for row in rows]


async def _catalogue(conn: asyncpg.Connection) -> list[SportOption]:
    return [SportOption(**row) for row in await conn.fetch("SELECT name, enabled FROM registration_sports ORDER BY name")]


@router.get("/api/admin/sports", dependencies=[Depends(require_admin_mfa)], response_model=list[SportOption])
async def sports_catalogue(conn: asyncpg.Connection = Depends(get_db)) -> list[SportOption]:
    return await _catalogue(conn)


@router.put("/api/admin/sports", dependencies=[Depends(require_admin_write)], response_model=list[SportOption])
async def save_sports(payload: SportsSelection, conn: asyncpg.Connection = Depends(get_db)) -> list[SportOption]:
    async with conn.transaction():
        catalogue = await _catalogue(conn)
        if set(payload.enabled) - {sport.name for sport in catalogue}:
            raise ConflictError("В списке есть неизвестный вид спорта.", code="unknown_sport")
        await conn.execute("UPDATE registration_sports SET enabled = name = ANY($1::text[])", payload.enabled)
        return await _catalogue(conn)
