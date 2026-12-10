"""Server-authoritative contest ledger. No client-supplied scores or completion flags.

Booking times have UTC-labelled Moscow wall hours (see core/session_time).
Contest bounds and confirmation timestamps are real instants. Freeze the same
eligible ledger used for the live ranking under the contest row lock.
"""

from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.exceptions import APIError, NotFoundError
from app.repositories import notifications
from app.schemas.contest import RULES_VERSION

MOSCOW = ZoneInfo("Europe/Moscow")


def now():
    return datetime.now(timezone.utc)


def bounds(month: date):
    if month.day != 1 or month < date(2026, 12, 1):
        raise APIError(
            "Укажите месяц начиная с декабря 2026 года.",
            status_code=422,
            code="bad_month",
        )
    start = date(2026, 12, 11) if month == date(2026, 12, 1) else month.replace(day=4)
    end = month + timedelta(days=monthrange(month.year, month.month)[1])
    review = datetime.combine(end + timedelta(days=3), time(), MOSCOW)
    return start, end, review


def phase(c, at=None):
    at = at or now()
    if c["finalized_at"]:
        return "finalized"
    day = at.astimezone(MOSCOW).date()
    if not c["published"]:
        return "draft"
    if day < c["start_date"]:
        return "upcoming"
    if day < c["end_date"]:
        return "active"
    return "review"


async def get(conn, contest_id, *, lock=False):
    row = await conn.fetchrow(
        "SELECT * FROM contests WHERE id=$1" + (" FOR UPDATE" if lock else ""),
        contest_id,
    )
    if not row:
        raise NotFoundError("Конкурс не найден")
    return dict(row)


# Exclude both sides of any overlap; splitting one physical session into concurrent
# bookings cannot inflate scores. Payment/confirmation joins are 1:1, never fan out.
ELIGIBLE = """
WITH raw AS (
 SELECT b.id AS booking_id,b.athlete_user_id AS user_id,b.coach_user_id,
        b.starts_at, b.starts_at+make_interval(mins=>b.duration_minutes) AS ends_at,
        (b.starts_at AT TIME ZONE 'UTC')::date AS day,
        greatest(c.confirmed_at,c.coach_marked_at,
          ((b.starts_at AT TIME ZONE 'UTC') AT TIME ZONE 'Europe/Moscow')+make_interval(mins=>b.duration_minutes)) AS reached_at
 FROM bookings b
 JOIN trainings t ON t.id=b.training_id
 JOIN payments p ON p.booking_id=b.id
 JOIN session_confirmations c ON c.booking_id=b.id
 JOIN users a ON a.id=b.athlete_user_id
 JOIN users coach ON coach.id=b.coach_user_id
 WHERE b.status='confirmed' AND t.type='personal' AND t.status<>'cancelled' AND t.deleted_at IS NULL
 AND b.duration_minutes>0 AND b.coach_user_id<>b.athlete_user_id
 AND NOT EXISTS(SELECT 1 FROM bookings duplicate WHERE duplicate.training_id=b.training_id AND duplicate.id<>b.id AND duplicate.status='confirmed')
 AND a.deleted_at IS NULL AND NOT (a.is_banned AND (a.banned_until IS NULL OR a.banned_until>$4))
 AND coach.deleted_at IS NULL AND NOT (coach.is_banned AND (coach.banned_until IS NULL OR coach.banned_until>$4))
 AND b.starts_at >= ($2::date::timestamp AT TIME ZONE 'UTC') AND b.starts_at < ($3::date::timestamp AT TIME ZONE 'UTC')
 AND ((b.starts_at AT TIME ZONE 'UTC') AT TIME ZONE 'Europe/Moscow')+make_interval(mins=>b.duration_minutes) <= $4
 AND b.created_at <= (b.starts_at AT TIME ZONE 'UTC') AT TIME ZONE 'Europe/Moscow'
 AND p.payer_user_id=b.athlete_user_id AND p.coach_user_id=b.coach_user_id
 AND p.status='paid' AND p.gross_kopecks>0 AND p.refunded_kopecks=0 AND p.refund_reserved_kopecks=0 AND p.paid_at <= $4
 AND c.state='confirmed' AND c.confirmed_at <= $4
 AND ((c.confirmed_method='athlete' AND c.confirmed_by=b.athlete_user_id) OR (c.confirmed_method='code' AND c.confirmed_by=b.coach_user_id))
 AND (c.coach_marked_at <= $4 OR c.confirmed_method='code')
 AND NOT EXISTS(SELECT 1 FROM contest_exclusions x WHERE x.contest_id=$1 AND x.booking_id=b.id)
), eligible AS (
 SELECT r.* FROM raw r WHERE NOT EXISTS (
 SELECT 1 FROM raw other WHERE other.booking_id<>r.booking_id
 AND (other.user_id=r.user_id OR other.coach_user_id=r.coach_user_id)
 AND other.starts_at<r.ends_at AND other.ends_at>r.starts_at)
)
"""


async def eligible(conn, c, at=None):
    cutoff = min(at or now(), c["review_until"])
    return await conn.fetch(
        ELIGIBLE
        + """
 SELECT e.* FROM eligible e JOIN contest_participants cp ON cp.contest_id=$1 AND cp.user_id=e.user_id
 WHERE cp.joined_at <= $4 ORDER BY e.starts_at,e.booking_id
 """,
        c["id"],
        c["start_date"],
        c["end_date"],
        cutoff,
    )


async def ranking(conn, c):
    if c["finalized_at"]:
        return [
            dict(r)
            for r in await conn.fetch(
                "SELECT user_id,place,training_count,active_days,reached_at FROM contest_results WHERE contest_id=$1 ORDER BY place",
                c["id"],
            )
        ]
    rows = await eligible(conn, c)
    scores = {}
    for r in rows:
        item = scores.setdefault(
            r["user_id"],
            {
                "user_id": r["user_id"],
                "training_count": 0,
                "days": set(),
                "reached_at": r["reached_at"],
            },
        )
        item["training_count"] += 1
        item["days"].add(r["day"])
        item["reached_at"] = max(item["reached_at"], r["reached_at"])
    ordered = sorted(
        scores.values(),
        key=lambda s: (
            -s["training_count"],
            -len(s["days"]),
            s["reached_at"],
            str(s["user_id"]),
        ),
    )
    return [
        {
            "user_id": s["user_id"],
            "place": i + 1,
            "training_count": s["training_count"],
            "active_days": len(s["days"]),
            "reached_at": s["reached_at"],
        }
        for i, s in enumerate(ordered)
    ]


async def notify(conn, user_id, contest_id, title, body, key):
    await notifications.create_or_reschedule(
        conn,
        user_id=user_id,
        category="contest",
        title=title,
        body=body,
        entity_type="contest",
        entity_id=contest_id,
        send_at=now(),
        dedup_key=f"contest:{key}:{contest_id}:{user_id}",
    )


async def view(conn, c, user=None, *, admin=False):
    scores = await ranking(conn, c)
    me = None
    entered = False
    if user:
        entered = bool(
            await conn.fetchval(
                "SELECT 1 FROM contest_participants WHERE contest_id=$1 AND user_id=$2",
                c["id"],
                user["id"],
            )
        )
        me = next((s for s in scores if s["user_id"] == user["id"]), None)
    visible = scores if admin else scores[:50]
    people = await conn.fetch(
        "SELECT id,first_name,last_name,deleted_at,is_banned FROM users WHERE id=ANY($1::uuid[])",
        [s["user_id"] for s in visible],
    )
    names = {
        p["id"]: (
            "Участник"
            if p["deleted_at"] or p["is_banned"]
            else (p["first_name"] or "Участник")
            + ((" " + p["last_name"][0] + ".") if p["last_name"] else "")
        )
        for p in people
    }
    awards = {
        r["user_id"]: dict(r)
        for r in await conn.fetch(
            "SELECT user_id,delivered_at,received_at,public_note FROM contest_awards WHERE contest_id=$1",
            c["id"],
        )
    }

    def public(s):
        return {
            "place": s["place"],
            "name": names.get(s["user_id"], "Участник"),
            "training_count": s["training_count"],
            "active_days": s["active_days"],
            "is_me": bool(user and s["user_id"] == user["id"]),
            "award": {
                k: v for k, v in awards.get(s["user_id"], {}).items() if k != "user_id"
            }
            or None,
            **({"user_id": s["user_id"]} if admin else {}),
        }

    own = (
        {
            "place": me["place"] if me else None,
            "training_count": me["training_count"] if me else 0,
            "active_days": me["active_days"] if me else 0,
        }
        if entered
        else None
    )
    return {
        "id": c["id"],
        "month": c["month"],
        "title": c["title"],
        "theme": c["theme"],
        "banner_url": c["banner_url"],
        "start_date": c["start_date"],
        "end_date": c["end_date"],
        "review_until": c["review_until"],
        "phase": phase(c),
        "published": c["published"],
        "finalized_at": c["finalized_at"],
        "rules_version": RULES_VERSION,
        "prizes": [
            dict(r)
            for r in await conn.fetch(
                "SELECT place,title,description FROM contest_prizes WHERE contest_id=$1 ORDER BY place",
                c["id"],
            )
        ],
        "leaderboard": [public(s) for s in visible],
        "participant_count": await conn.fetchval(
            "SELECT count(*) FROM contest_participants WHERE contest_id=$1", c["id"]
        ),
        "my_result": own,
        "my_award": awards.get(user["id"]) if user and user["id"] in awards else None,
        "can_join": bool(
            user
            and user.get("preferred_role") == "player"
            and phase(c) == "active"
            and not entered
        ),
        "can_finalize": now() >= c["review_until"]
        and c["published"]
        and not c["finalized_at"],
    }
