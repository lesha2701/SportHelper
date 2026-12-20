"""Monthly contests: public ranking, opt-in and private winner correspondence."""

from datetime import date
from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends
from app.api.deps import (
    AuthContext,
    get_db,
    get_current_user,
    get_optional_user,
    require_admin_mfa,
    require_admin_write,
    require_admin_recent_mfa,
)
from app.core.exceptions import APIError, ForbiddenError, NotFoundError
from app.schemas.contest import ContestIn, JoinIn, ReasonIn, MessageIn, DeliveryIn
from app.services import contests as svc, admin_audit
from app.config import get_settings
from app.repositories import users as users_repo, notifications as notifications_repo

router = APIRouter(prefix="/api/contests", tags=["contests"])
admin_router = APIRouter(prefix="/api/admin/contests", tags=["admin"])


async def public_contest(conn, contest_id):
    c = await svc.get(conn, contest_id)
    if not c["published"]:
        raise NotFoundError("Конкурс не найден")
    return c


@router.get("")
async def listing(conn: asyncpg.Connection = Depends(get_db)):
    rows = await conn.fetch(
        "SELECT id,title,start_date,end_date,finalized_at FROM contests WHERE published ORDER BY start_date DESC LIMIT 36"
    )
    return [dict(r) for r in rows]


@router.get("/current")
async def current(
    preview: bool = False,
    user=Depends(get_optional_user),
    conn: asyncpg.Connection = Depends(get_db),
):
    today = svc.now().astimezone(svc.MOSCOW).date()
    row = await conn.fetchrow(
        "SELECT * FROM contests WHERE published AND start_date<=$1 ORDER BY start_date DESC LIMIT 1",
        today,
    )
    if not row:
        row = await conn.fetchrow(
            "SELECT * FROM contests WHERE published ORDER BY start_date LIMIT 1"
        )
    if row and preview:
        return {
            key: row[key]
            for key in ("id", "title", "theme", "banner_url", "start_date", "end_date")
        } | {"phase": svc.phase(row)}
    return await svc.view(conn, dict(row), user) if row else None


@router.get("/{contest_id}")
async def detail(
    contest_id: UUID,
    user=Depends(get_optional_user),
    conn: asyncpg.Connection = Depends(get_db),
):
    return await svc.view(conn, await public_contest(conn, contest_id), user)


@router.post("/{contest_id}/join")
async def join(
    contest_id: UUID,
    payload: JoinIn,
    user=Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
):
    if user.get("preferred_role") != "player":
        raise ForbiddenError("В конкурсе участвуют спортсмены.")
    async with conn.transaction():
        c = await svc.get(conn, contest_id, lock=True)
        joined_at = svc.now()
        if svc.phase(c, at=joined_at) != "active":
            raise APIError(
                "Вступить можно только во время конкурса.",
                status_code=409,
                code="contest_closed",
            )
        await conn.execute(
            """INSERT INTO contest_participants(contest_id,user_id,rules_version,joined_at)
               VALUES($1,$2,$3,$4) ON CONFLICT DO NOTHING""",
            contest_id,
            user["id"],
            payload.rules_version,
            joined_at,
        )
    return await svc.view(conn, c, user)


async def award(conn, contest_id, user_id, *, lock=False):
    r = await conn.fetchrow(
        "SELECT * FROM contest_awards WHERE contest_id=$1 AND user_id=$2"
        + (" FOR UPDATE" if lock else ""),
        contest_id,
        user_id,
    )
    if not r:
        raise NotFoundError("Призовое место не найдено")
    return dict(r)


async def thread(conn, contest_id, user_id):
    return [
        dict(r)
        for r in await conn.fetch(
            "SELECT id,from_admin,body,created_at FROM contest_messages WHERE contest_id=$1 AND user_id=$2 ORDER BY id DESC LIMIT 100",
            contest_id,
            user_id,
        )
    ]


@router.get("/{contest_id}/messages")
async def messages(
    contest_id: UUID,
    user=Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
):
    await award(conn, contest_id, user["id"])
    return await thread(conn, contest_id, user["id"])


async def send(conn, contest_id, user_id, sender_id, body, from_admin):
    async with conn.transaction():
        await award(conn, contest_id, user_id, lock=True)
        recent = await conn.fetchval(
            "SELECT count(*) FROM contest_messages WHERE sender_id=$1 AND created_at>now()-interval '1 minute'",
            sender_id,
        )
        if recent >= 10:
            raise APIError(
                "Слишком много сообщений. Подождите минуту.",
                status_code=429,
                code="rate_limited",
            )
        message_id = await conn.fetchval(
            "INSERT INTO contest_messages(contest_id,user_id,sender_id,from_admin,body) VALUES($1,$2,$3,$4,$5) RETURNING id",
            contest_id,
            user_id,
            sender_id,
            from_admin,
            body,
        )
        if from_admin:
            await admin_audit.record(
                conn,
                sender_id,
                "contest_message",
                target_type="contest",
                target_id=contest_id,
                extra={"winner": user_id, "message_id": message_id},
            )
            await svc.notify(
                conn,
                user_id,
                contest_id,
                "Команда SportArenaGlobal написала вам",
                "Откройте конкурс: обсудим получение вашего приза.",
                f"message:{message_id}",
            )
        else:
            for admin_id in await users_repo.list_review_admin_ids(
                conn, get_settings().admin_emails_list
            ):
                await notifications_repo.create_or_reschedule(
                    conn,
                    user_id=admin_id,
                    category="contest",
                    title="Победитель ответил команде",
                    body="Откройте переписку конкурса в админ-панели.",
                    entity_type="contest_admin",
                    entity_id=contest_id,
                    send_at=svc.now(),
                    dedup_key=f"contest_reply:{message_id}:{admin_id}",
                )
    return await thread(conn, contest_id, user_id)


@router.post("/{contest_id}/messages")
async def write(
    contest_id: UUID,
    payload: MessageIn,
    user=Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
):
    return await send(conn, contest_id, user["id"], user["id"], payload.body, False)


@router.post("/{contest_id}/received")
async def received(
    contest_id: UUID,
    user=Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
):
    async with conn.transaction():
        a = await award(conn, contest_id, user["id"], lock=True)
        if not a["delivered_at"]:
            raise APIError(
                "Команда ещё не отметила передачу приза.",
                status_code=409,
                code="not_delivered",
            )
        await conn.execute(
            "UPDATE contest_awards SET received_at=coalesce(received_at,now()) WHERE contest_id=$1 AND user_id=$2",
            contest_id,
            user["id"],
        )
    return await detail(contest_id, user, conn)


@admin_router.get("")
async def admin_list(
    ctx: AuthContext = Depends(require_admin_mfa),
    conn: asyncpg.Connection = Depends(get_db),
):
    return [
        dict(r)
        for r in await conn.fetch(
            "SELECT id,month,title,start_date,end_date,published,finalized_at FROM contests ORDER BY month DESC LIMIT 48"
        )
    ]


@admin_router.get("/{contest_id}")
async def admin_detail(
    contest_id: UUID,
    ctx: AuthContext = Depends(require_admin_mfa),
    conn: asyncpg.Connection = Depends(get_db),
):
    return await svc.view(conn, await svc.get(conn, contest_id), admin=True)


@admin_router.post("")
async def save(
    payload: ContestIn,
    ctx: AuthContext = Depends(require_admin_write),
    conn: asyncpg.Connection = Depends(get_db),
):
    start, end, review = svc.bounds(payload.month)
    if payload.month > date(svc.now().year + 2, 12, 1):
        raise APIError("Выберите ближайший месяц.", status_code=422, code="bad_month")
    async with conn.transaction():
        # Serialise creation as well as updates; one configuration per month.
        await conn.execute("SELECT pg_advisory_xact_lock(7161001)")
        old = await conn.fetchrow(
            "SELECT * FROM contests WHERE month=$1 FOR UPDATE", payload.month
        )
        if old and (
            old["finalized_at"]
            or (
                old["published"]
                and svc.now().astimezone(svc.MOSCOW).date() >= old["start_date"]
            )
        ):
            raise APIError(
                "После старта название, призы и оформление конкурса зафиксированы.",
                status_code=409,
                code="contest_locked",
            )
        if svc.now().astimezone(svc.MOSCOW).date() >= start:
            raise APIError(
                "Подготовьте конкурс до начала периода.",
                status_code=409,
                code="contest_started",
            )
        cid = await conn.fetchval(
            """INSERT INTO contests(month,title,theme,banner_url,start_date,end_date,review_until)
          VALUES($1,$2,$3,$4,$5,$6,$7) ON CONFLICT(month) DO UPDATE SET title=$2,theme=$3,banner_url=$4,updated_at=now() RETURNING id""",
            payload.month,
            payload.title,
            payload.theme,
            str(payload.banner_url) if payload.banner_url else None,
            start,
            end,
            review,
        )
        await conn.execute("DELETE FROM contest_prizes WHERE contest_id=$1", cid)
        for p in payload.prizes:
            await conn.execute(
                "INSERT INTO contest_prizes(contest_id,place,title,description) VALUES($1,$2,$3,$4)",
                cid,
                p.place,
                p.title.strip(),
                p.description,
            )
        await admin_audit.record(
            conn,
            ctx.user["id"],
            "contest_save",
            target_type="contest",
            target_id=cid,
            after={
                "month": payload.month,
                "title": payload.title,
                "prizes": [p.model_dump() for p in payload.prizes],
            },
        )
    return await svc.view(conn, await svc.get(conn, cid), admin=True)


@admin_router.post("/{contest_id}/publish")
async def publish(
    contest_id: UUID,
    ctx: AuthContext = Depends(require_admin_write),
    conn: asyncpg.Connection = Depends(get_db),
):
    async with conn.transaction():
        c = await svc.get(conn, contest_id, lock=True)
        if not c["published"]:
            if svc.now().astimezone(svc.MOSCOW).date() >= c["start_date"]:
                raise APIError(
                    "Период уже начался. Публикуйте конкурс заранее.",
                    status_code=409,
                    code="contest_started",
                )
            prizes = await conn.fetch(
                "SELECT * FROM contest_prizes WHERE contest_id=$1", contest_id
            )
            if len(prizes) != 3 or any(not p["description"].strip() for p in prizes):
                raise APIError(
                    "Заполните три приза и условия получения.",
                    status_code=422,
                    code="prizes_incomplete",
                )
            await conn.execute(
                "UPDATE contests SET published=true WHERE id=$1", contest_id
            )
            await admin_audit.record(
                conn,
                ctx.user["id"],
                "contest_publish",
                target_type="contest",
                target_id=contest_id,
            )
    return await svc.view(conn, await svc.get(conn, contest_id), admin=True)


@admin_router.post("/{contest_id}/finalize")
async def finalize(
    contest_id: UUID,
    ctx: AuthContext = Depends(require_admin_recent_mfa),
    conn: asyncpg.Connection = Depends(get_db),
):
    try:
        async with conn.transaction(isolation="repeatable_read"):
            c = await svc.get(conn, contest_id, lock=True)
            if not c["published"] or svc.now() < c["review_until"]:
                raise APIError(
                    "Итоги доступны после 72 часов проверки.",
                    status_code=409,
                    code="review_not_over",
                )
            if not c["finalized_at"]:
                scores = await svc.ranking(conn, c)
                for s in scores:
                    await conn.execute(
                        "INSERT INTO contest_results(contest_id,user_id,place,training_count,active_days,reached_at) VALUES($1,$2,$3,$4,$5,$6)",
                        contest_id,
                        s["user_id"],
                        s["place"],
                        s["training_count"],
                        s["active_days"],
                        s["reached_at"],
                    )
                    if s["place"] <= 3:
                        await conn.execute(
                            "INSERT INTO contest_awards(contest_id,user_id) VALUES($1,$2)",
                            contest_id,
                            s["user_id"],
                        )
                        await svc.notify(
                            conn,
                            s["user_id"],
                            contest_id,
                            "Вы в тройке победителей! 🏆",
                            f'Ваше место — {s["place"]}. Откройте конкурс: команда поможет получить приз.',
                            "winner",
                        )
                for b in await svc.eligible(conn, c):
                    await conn.execute(
                        "INSERT INTO contest_counted_bookings(contest_id,booking_id,user_id) VALUES($1,$2,$3)",
                        contest_id,
                        b["booking_id"],
                        b["user_id"],
                    )
                await conn.execute(
                    "UPDATE contests SET finalized_at=now(),finalized_by=$2 WHERE id=$1",
                    contest_id,
                    ctx.user["id"],
                )
                await admin_audit.record(
                    conn,
                    ctx.user["id"],
                    "contest_finalize",
                    target_type="contest",
                    target_id=contest_id,
                    after={"ranked_participants": len(scores)},
                )
    except asyncpg.SerializationError:
        # A concurrent finalization may have committed while this snapshot waited.
        latest = await svc.get(conn, contest_id)
        if not latest["finalized_at"]:
            raise APIError(
                "Данные изменились во время проверки. Повторите фиксацию.",
                status_code=409,
                code="contest_changed",
            ) from None
    return await svc.view(conn, await svc.get(conn, contest_id), admin=True)


@admin_router.get("/{contest_id}/bookings")
async def bookings(
    contest_id: UUID,
    ctx: AuthContext = Depends(require_admin_mfa),
    conn: asyncpg.Connection = Depends(get_db),
):
    c = await svc.get(conn, contest_id)
    rows = await conn.fetch(
        """SELECT b.id,b.athlete_user_id,b.coach_user_id,b.starts_at,b.duration_minutes,
      b.status,p.status AS payment_status,c.state AS confirmation_state,c.coach_marked_at,c.confirmed_method,
      x.reason AS exclusion_reason FROM bookings b
      JOIN contest_participants cp ON cp.contest_id=$1 AND cp.user_id=b.athlete_user_id
      LEFT JOIN payments p ON p.booking_id=b.id LEFT JOIN session_confirmations c ON c.booking_id=b.id
      LEFT JOIN contest_exclusions x ON x.contest_id=$1 AND x.booking_id=b.id
      WHERE (b.starts_at AT TIME ZONE 'UTC')::date >=$2 AND (b.starts_at AT TIME ZONE 'UTC')::date <$3
      ORDER BY b.starts_at DESC LIMIT 1000""",
        contest_id,
        c["start_date"],
        c["end_date"],
    )
    counted = (
        {b["booking_id"] for b in await svc.eligible(conn, c)}
        if not c["finalized_at"]
        else set(
            await conn.fetchval(
                "SELECT coalesce(array_agg(booking_id),ARRAY[]::uuid[]) FROM contest_counted_bookings WHERE contest_id=$1",
                contest_id,
            )
        )
    )
    return [{**dict(r), "counted": r["id"] in counted} for r in rows]


@admin_router.post("/{contest_id}/exclude/{booking_id}")
async def exclude(
    contest_id: UUID,
    booking_id: UUID,
    payload: ReasonIn,
    ctx: AuthContext = Depends(require_admin_write),
    conn: asyncpg.Connection = Depends(get_db),
):
    async with conn.transaction():
        c = await svc.get(conn, contest_id, lock=True)
        if c["finalized_at"]:
            raise APIError(
                "Итоги уже зафиксированы.", status_code=409, code="contest_locked"
            )
        belongs = await conn.fetchval(
            "SELECT 1 FROM bookings WHERE id=$1 AND (starts_at AT TIME ZONE 'UTC')::date >=$2 AND (starts_at AT TIME ZONE 'UTC')::date <$3",
            booking_id,
            c["start_date"],
            c["end_date"],
        )
        if not belongs:
            raise NotFoundError("Тренировка не относится к конкурсу")
        if len(payload.reason.strip()) < 5:
            raise APIError(
                "Укажите причину исключения.", status_code=422, code="reason_required"
            )
        await conn.execute(
            "INSERT INTO contest_exclusions(contest_id,booking_id,reason,admin_id) VALUES($1,$2,$3,$4) ON CONFLICT(contest_id,booking_id) DO NOTHING",
            contest_id,
            booking_id,
            payload.reason.strip(),
            ctx.user["id"],
        )
        await admin_audit.record(
            conn,
            ctx.user["id"],
            "contest_exclude",
            target_type="contest",
            target_id=contest_id,
            reason=payload.reason,
            extra={"booking_id": booking_id},
        )
    return {"ok": True}


@admin_router.delete("/{contest_id}/exclude/{booking_id}")
async def restore(
    contest_id: UUID,
    booking_id: UUID,
    payload: ReasonIn,
    ctx: AuthContext = Depends(require_admin_write),
    conn: asyncpg.Connection = Depends(get_db),
):
    async with conn.transaction():
        c = await svc.get(conn, contest_id, lock=True)
        if c["finalized_at"]:
            raise APIError(
                "Итоги уже зафиксированы.", status_code=409, code="contest_locked"
            )
        if len(payload.reason.strip()) < 5:
            raise APIError(
                "Укажите причину восстановления.",
                status_code=422,
                code="reason_required",
            )
        await conn.execute(
            "DELETE FROM contest_exclusions WHERE contest_id=$1 AND booking_id=$2",
            contest_id,
            booking_id,
        )
        await admin_audit.record(
            conn,
            ctx.user["id"],
            "contest_restore",
            target_type="contest",
            target_id=contest_id,
            reason=payload.reason,
            extra={"booking_id": booking_id},
        )
    return {"ok": True}


@admin_router.get("/{contest_id}/winners/{user_id}/messages")
async def admin_messages(
    contest_id: UUID,
    user_id: UUID,
    ctx: AuthContext = Depends(require_admin_mfa),
    conn: asyncpg.Connection = Depends(get_db),
):
    await award(conn, contest_id, user_id)
    return await thread(conn, contest_id, user_id)


@admin_router.post("/{contest_id}/winners/{user_id}/messages")
async def admin_write(
    contest_id: UUID,
    user_id: UUID,
    payload: MessageIn,
    ctx: AuthContext = Depends(require_admin_write),
    conn: asyncpg.Connection = Depends(get_db),
):
    return await send(conn, contest_id, user_id, ctx.user["id"], payload.body, True)


@admin_router.post("/{contest_id}/winners/{user_id}/delivered")
async def delivered(
    contest_id: UUID,
    user_id: UUID,
    payload: DeliveryIn,
    ctx: AuthContext = Depends(require_admin_write),
    conn: asyncpg.Connection = Depends(get_db),
):
    async with conn.transaction():
        a = await award(conn, contest_id, user_id, lock=True)
        if a["received_at"]:
            raise APIError(
                "Получение уже подтверждено победителем.",
                status_code=409,
                code="award_locked",
            )
        await conn.execute(
            "UPDATE contest_awards SET delivered_at=coalesce(delivered_at,now()),public_note=$3 WHERE contest_id=$1 AND user_id=$2",
            contest_id,
            user_id,
            payload.public_note,
        )
        await admin_audit.record(
            conn,
            ctx.user["id"],
            "contest_delivered",
            target_type="contest",
            target_id=contest_id,
            after={"winner": user_id, "public_note": payload.public_note},
        )
        await svc.notify(
            conn,
            user_id,
            contest_id,
            "Приз передан — подтвердите получение",
            "Если приз уже у вас, подтвердите получение на странице конкурса.",
            "delivered",
        )
    return {"ok": True}
