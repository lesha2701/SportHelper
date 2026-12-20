"""Contest anti-abuse, privacy, cutoffs and winner lifecycle on real PostgreSQL."""

from datetime import date, datetime, timezone
import pytest
from app.services import contests as svc
from tests.admin_world import sql, sql_value, world, pg, live_client  # noqa:F401
from tests.test_finance import fin, paid_booking  # noqa:F401

BASE = "/api/contests"
ADMIN = "/api/admin/contests"
JOIN = {"accepted": True, "rules_version": "2026-12-v1"}


@pytest.fixture
def setup(fin, monkeypatch):
    monkeypatch.setattr(
        svc, "now", lambda: datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    )
    coach, player, b, payment_id = paid_booking(fin)
    # Keep the payment on the same timeline as the contest's frozen clock.
    sql(
        fin.dsn,
        "UPDATE payments SET paid_at='2026-12-14 08:05Z' WHERE id=$1::uuid",
        payment_id,
    )
    b["training_id"] = str(
        sql_value(
            fin.dsn, "SELECT training_id FROM bookings WHERE id=$1::uuid", b["id"]
        )
    )
    cid = str(sql_value(fin.dsn, "SELECT id FROM contests WHERE month='2026-12-01'"))
    sql(
        fin.dsn,
        "UPDATE bookings SET starts_at='2026-12-15 10:00Z',created_at='2026-12-14 08:00Z' WHERE id=$1::uuid",
        b["id"],
    )
    sql(
        fin.dsn,
        "UPDATE trainings SET status='completed' WHERE id=$1::uuid",
        b["training_id"],
    )
    sql(
        fin.dsn,
        """INSERT INTO session_confirmations(booking_id,state,coach_marked_at,confirmed_at,confirmed_by,confirmed_method)
        VALUES($1::uuid,'confirmed','2026-12-15 09:00Z','2026-12-15 09:01Z',$2::uuid,'athlete')""",
        b["id"],
        player.user_id,
    )
    return fin, coach, player, b, cid


def score(s):
    return s[2].ok("GET", f"{BASE}/{s[4]}")


def join(s):
    return s[2].ok("POST", f"{BASE}/{s[4]}/join", json=JOIN)


def test_opt_in_required_idempotent_and_no_private_identity_in_public_ranking(setup):
    f, c, p, b, cid = setup
    assert score(setup)["leaderboard"] == []
    assert join(setup)["my_result"]["training_count"] == 1
    assert join(setup)["participant_count"] == 1
    public = f.world.client.get(f"{BASE}/{cid}").json()
    text = str(public["leaderboard"])
    assert "user_id" not in text and p.user_id not in text and "email" not in text
    assert (
        f.world.admin.ok("GET", f"{ADMIN}/{cid}")["leaderboard"][0]["user_id"]
        == p.user_id
    )


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE payments SET status='awaiting',paid_at=NULL",
        "UPDATE payments SET paid_at='2026-12-20 12:01Z'",
        "UPDATE payments SET status='refunded',refunded_kopecks=gross_kopecks,refund_reserved_kopecks=gross_kopecks",
        "UPDATE payments SET refund_reserved_kopecks=100",
        "UPDATE session_confirmations SET coach_marked_at=NULL",
        "UPDATE session_confirmations SET state='auto_confirmed',confirmed_method='auto',confirmed_by=NULL",
        "UPDATE session_confirmations SET state='awaiting',confirmed_at=NULL,confirmed_by=NULL,confirmed_method=NULL",
        "UPDATE trainings SET status='cancelled' WHERE id IN (SELECT training_id FROM bookings)",
        "UPDATE bookings SET status='cancelled'",
        "UPDATE bookings SET starts_at='2026-12-10 10:00Z',created_at='2026-12-09 08:00Z'",
        "UPDATE bookings SET starts_at='2027-01-01 10:00Z'",
        "UPDATE bookings SET created_at='2026-12-15 08:00Z'",
        "UPDATE bookings SET starts_at='2026-12-21 10:00Z'",
        "UPDATE session_confirmations SET confirmed_at='2027-01-04 00:01+03'",
    ],
)
def test_no_score_without_all_server_conditions(setup, change):
    sql(setup[0].dsn, change)
    assert join(setup)["my_result"]["training_count"] == 0


def test_athlete_code_counts_as_both_sides_without_separate_mark(setup):
    f, c, p, b, cid = setup
    sql(
        f.dsn,
        "UPDATE session_confirmations SET coach_marked_at=NULL,confirmed_method='code',confirmed_by=$1::uuid",
        c.user_id,
    )
    assert join(setup)["my_result"]["training_count"] == 1


def test_no_join_before_start_after_end_or_as_coach_and_rules_must_be_explicit(
    setup, monkeypatch
):
    f, c, p, b, cid = setup
    assert c.call("POST", f"{BASE}/{cid}/join", json=JOIN).status_code == 403
    assert (
        p.call(
            "POST", f"{BASE}/{cid}/join", json={**JOIN, "accepted": False}
        ).status_code
        == 422
    )
    for at in [
        datetime(2026, 12, 10, 20, 59, tzinfo=timezone.utc),
        datetime(2026, 12, 31, 21, tzinfo=timezone.utc),
    ]:
        monkeypatch.setattr(svc, "now", lambda: at)
        assert p.call("POST", f"{BASE}/{cid}/join", json=JOIN).status_code == 409


def test_admin_prizes_are_month_specific_and_started_contest_locked(setup):
    f, c, p, b, cid = setup
    body = {
        "month": "2027-01-01",
        "title": "Январский вызов",
        "theme": "energy",
        "prizes": [
            {
                "place": i,
                "title": f"Приз {i}",
                "description": "Все регионы, онлайн или доставка.",
            }
            for i in [1, 2, 3]
        ],
    }
    next_ = f.world.admin.ok("POST", ADMIN, json=body)
    assert next_["start_date"] == "2027-01-04" and next_["end_date"] == "2027-02-01"
    assert f.world.client.get(f'{BASE}/{next_["id"]}').status_code == 404
    f.world.admin.ok("POST", f'{ADMIN}/{next_["id"]}/publish')
    assert f.world.client.get(f'{BASE}/{next_["id"]}').status_code == 200
    assert score(setup)["prizes"][0]["title"] == "Бесплатная тренировка с топ-тренером"
    assert score(setup)["prizes"][1]["title"] == "Билеты на игру МБА (Москва)"
    assert (
        f.world.admin.call(
            "POST", ADMIN, json={**body, "month": "2026-12-01"}
        ).status_code
        == 409
    )
    assert p.call("POST", ADMIN, json=body).status_code == 403
    assert (
        f.world.admin.call(
            "POST", ADMIN, json={**body, "prizes": [body["prizes"][0]] * 3}
        ).status_code
        == 422
    )


def test_audit_freeze_private_thread_and_two_sided_prize_confirmation(
    setup, monkeypatch
):
    f, c, p, b, cid = setup
    join(setup)
    route = f'{ADMIN}/{cid}/exclude/{b["id"]}'
    assert p.call("POST", route, json={"reason": "Накрутка"}).status_code == 403
    f.world.admin.ok("POST", route, json={"reason": "Проверяем проведение"})
    assert score(setup)["my_result"]["training_count"] == 0
    f.world.admin.ok("DELETE", route, json={"reason": "Проведение подтверждено"})
    assert score(setup)["my_result"]["training_count"] == 1
    assert f.world.admin.call("POST", f"{ADMIN}/{cid}/finalize").status_code == 409
    monkeypatch.setattr(
        svc, "now", lambda: datetime(2027, 1, 3, 21, tzinfo=timezone.utc)
    )
    result = f.world.admin.ok("POST", f"{ADMIN}/{cid}/finalize")
    assert result["phase"] == "finalized"
    assert (
        f.world.admin.ok("POST", f"{ADMIN}/{cid}/finalize")["leaderboard"]
        == result["leaderboard"]
    )
    assert (
        sql_value(f.dsn, "SELECT count(*) FROM notifications WHERE category='contest'")
        == 1
    )
    sql(
        f.dsn,
        "UPDATE payments SET status='refunded',refunded_kopecks=gross_kopecks,refund_reserved_kopecks=gross_kopecks",
    )
    assert score(setup)["my_result"]["training_count"] == 1
    assert (
        f.world.admin.call("POST", route, json={"reason": "После итогов"}).status_code
        == 409
    )
    winner = f"{ADMIN}/{cid}/winners/{p.user_id}"
    f.world.admin.ok(
        "POST", winner + "/messages", json={"body": "Поздравляем! Обсудим вручение."}
    )
    assert (
        p.ok("GET", f"{BASE}/{cid}/messages")[0]["body"]
        == "Поздравляем! Обсудим вручение."
    )
    assert c.call("GET", f"{BASE}/{cid}/messages").status_code == 404
    assert (
        c.call(
            "GET", f"{BASE}/{cid}/messages", params={"user_id": p.user_id}
        ).status_code
        == 404
    )
    p.ok(
        "POST",
        f"{BASE}/{cid}/messages",
        json={"body": "Спасибо! Хочу согласовать время."},
    )
    assert p.call("POST", f"{BASE}/{cid}/received").status_code == 409
    f.world.admin.ok(
        "POST", winner + "/delivered", json={"public_note": "Тренировка проведена."}
    )
    assert score(setup)["my_award"]["received_at"] is None
    assert p.ok("POST", f"{BASE}/{cid}/received")["my_award"]["received_at"]
    assert (
        f.world.admin.call(
            "POST", winner + "/delivered", json={"public_note": "Изменить"}
        ).status_code
        == 409
    )
    assert (
        sql_value(
            f.dsn, "SELECT count(*) FROM admin_audit_log WHERE action LIKE 'contest_%'"
        )
        >= 4
    )


def test_three_day_pause_and_period_boundaries():
    assert svc.bounds(date(2026, 12, 1))[:2] == (date(2026, 12, 11), date(2027, 1, 1))
    start, end, review = svc.bounds(date(2028, 2, 1))
    assert start == date(2028, 2, 4) and end == date(2028, 3, 1)
    assert review.astimezone(timezone.utc) == datetime(
        2028, 3, 3, 21, tzinfo=timezone.utc
    )


def clone_booking(s, *, at, user=None, training_id=None):
    """SQL fixture for multiple independently booked sessions; production never accepts scores."""
    from uuid import uuid4, UUID

    f, c, p, b, cid = s
    original = dict(sql(f.dsn, "SELECT * FROM bookings WHERE id=$1::uuid", b["id"])[0])
    tid = training_id or original["training_id"]
    if training_id is None:
        tid = sql_value(
            f.dsn,
            """INSERT INTO trainings(type,training_date,start_time,duration_minutes,status,created_by)
          SELECT type,training_date,start_time,duration_minutes,status,created_by FROM trainings WHERE id=$1 RETURNING id""",
            tid,
        )
    bid = uuid4()
    athlete = UUID(user or p.user_id)
    sql(
        f.dsn,
        """INSERT INTO bookings(id,coach_user_id,athlete_user_id,starts_at,duration_minutes,format,currency,status,training_id,created_at)
      VALUES($1,$2,$3,$4::timestamptz,60,'online','RUB','confirmed',$5,'2026-12-10 00:00Z')""",
        bid,
        original["coach_user_id"],
        athlete,
        datetime.fromisoformat(at),
        tid,
    )
    sql(
        f.dsn,
        """INSERT INTO payments(booking_id,payer_user_id,coach_user_id,currency,gross_kopecks,commission_percent,platform_fee_kopecks,trainer_kopecks,status,paid_at)
      VALUES($1,$2,$3,'RUB',10000,20,2000,8000,'paid','2026-12-10 00:00Z')""",
        bid,
        athlete,
        original["coach_user_id"],
    )
    sql(
        f.dsn,
        """INSERT INTO session_confirmations(booking_id,state,coach_marked_at,confirmed_at,confirmed_by,confirmed_method)
      VALUES($1,'confirmed','2026-12-16 10:00Z','2026-12-16 10:01Z',$2,'athlete')""",
        bid,
        athlete,
    )
    return bid


def test_overlapping_sessions_and_duplicate_training_cannot_inflate_score(setup):
    f, c, p, b, cid = setup
    clone_booking(setup, at="2026-12-15 10:30Z")
    assert join(setup)["my_result"]["training_count"] == 0
    assert len(f.world.admin.ok("GET", f"{ADMIN}/{cid}/bookings")) == 2


def test_one_training_cannot_be_counted_as_two_bookings(setup):
    from uuid import UUID

    clone_booking(
        setup, at="2026-12-16 10:00Z", training_id=UUID(setup[3]["training_id"])
    )
    assert join(setup)["my_result"]["training_count"] == 0


def test_ranking_ties_use_days_then_time_and_my_result_exists_beyond_top(setup):
    from tests.admin_world import Browser

    f, c, p, b, cid = setup
    other = Browser(f.world.client, "second@example.com", "Другая", "player")
    clone_booking(setup, at="2026-12-16 12:00Z", user=other.user_id)
    clone_booking(setup, at="2026-12-17 12:00Z", user=other.user_id)
    clone_booking(setup, at="2026-12-15 12:00Z")
    join(setup)
    other.ok("POST", f"{BASE}/{cid}/join", json=JOIN)
    rows = score(setup)["leaderboard"]
    assert [r["active_days"] for r in rows] == [2, 1]
    assert score(setup)["my_result"]["place"] == 2
    assert other.ok("GET", f"{BASE}/{cid}")["my_result"]["place"] == 1
    # Same days/count: earlier final confirmation wins, regardless of join order.
    sql(
        f.dsn,
        "UPDATE bookings SET starts_at='2026-12-16 14:00Z' WHERE athlete_user_id=$1::uuid AND starts_at='2026-12-15 12:00Z'",
        p.user_id,
    )
    sql(
        f.dsn,
        "UPDATE session_confirmations SET confirmed_at='2026-12-17 10:00Z' WHERE booking_id IN(SELECT id FROM bookings WHERE athlete_user_id=$1::uuid)",
        other.user_id,
    )
    assert score(setup)["my_result"]["place"] == 1


def test_final_cutoff_is_moscow_and_late_coach_confirmation_not_counted(
    setup, monkeypatch
):
    f, c, p, b, cid = setup
    join(setup)
    monkeypatch.setattr(
        svc, "now", lambda: datetime(2027, 1, 5, 12, tzinfo=timezone.utc)
    )
    sql(
        f.dsn, "UPDATE session_confirmations SET coach_marked_at='2027-01-03 21:00:01Z'"
    )
    assert score(setup)["my_result"]["training_count"] == 0
    sql(
        f.dsn, "UPDATE session_confirmations SET coach_marked_at='2027-01-03 20:59:59Z'"
    )
    assert score(setup)["my_result"]["training_count"] == 1


def test_notifications_link_directly_to_contest():
    from app.services.background import _notification_url
    from app.config import get_settings
    from uuid import uuid4

    cid = uuid4()
    assert (
        _notification_url(
            {"category": "contest", "entity_id": cid},
            get_settings().model_copy(
                update={"app_base_url": "https://sportarenaglobal.ru"}
            ),
        )
        == f"https://sportarenaglobal.ru/contests/{cid}"
    )


def test_concurrent_finalization_creates_exactly_one_award_and_notification(
    setup, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor

    f, c, p, b, cid = setup
    join(setup)
    monkeypatch.setattr(
        svc, "now", lambda: datetime(2027, 1, 3, 21, tzinfo=timezone.utc)
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(
                lambda _: f.world.admin.call("POST", f"{ADMIN}/{cid}/finalize"),
                range(2),
            )
        )
    assert all(r.status_code == 200 for r in responses), [r.text for r in responses]
    assert sql_value(f.dsn, "SELECT count(*) FROM contest_results") == 1
    assert sql_value(f.dsn, "SELECT count(*) FROM contest_awards") == 1
    assert (
        sql_value(f.dsn, "SELECT count(*) FROM notifications WHERE category='contest'")
        == 1
    )


def test_reply_alert_targets_only_admins_and_uses_admin_url(setup, monkeypatch):
    from app.config import get_settings
    from app.services.background import _notification_url

    f, c, p, b, cid = setup
    join(setup)
    monkeypatch.setattr(
        svc, "now", lambda: datetime(2027, 1, 3, 21, tzinfo=timezone.utc)
    )
    f.world.admin.ok("POST", f"{ADMIN}/{cid}/finalize")
    p.ok(
        "POST",
        f"{BASE}/{cid}/messages",
        json={"body": "Спасибо, договоримся о получении."},
    )
    alerts = sql(f.dsn, "SELECT * FROM notifications WHERE entity_type='contest_admin'")
    assert len(alerts) == 1 and str(alerts[0]["user_id"]) == f.world.admin.user_id
    assert (
        _notification_url(
            dict(alerts[0]),
            get_settings().model_copy(
                update={"app_base_url": "https://sportarenaglobal.ru"}
            ),
        )
        == f"https://sportarenaglobal.ru/admin/contests?contest={cid}"
    )
    assert (
        c.call(
            "POST", f"{BASE}/{cid}/messages", json={"body": "Пишу вместо победителя"}
        ).status_code
        == 404
    )


def test_home_banner_is_public_and_does_not_recompute_or_expose_ranking(
    setup, monkeypatch
):
    async def fail(*args, **kwargs):
        raise AssertionError("The home banner must not load the scoring ledger")

    monkeypatch.setattr(svc, "ranking", fail)
    response = setup[0].world.client.get(
        "/api/contests/current", params={"preview": "true"}
    )
    assert response.status_code == 200
    assert set(response.json()) == {
        "id",
        "title",
        "theme",
        "banner_url",
        "start_date",
        "end_date",
        "phase",
    }
