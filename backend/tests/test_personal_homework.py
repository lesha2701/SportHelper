"""A booked personal session can assign library exercises without exposing team tasks or the whole library."""
from __future__ import annotations

from app.core import session_time
from tests.admin_world import live_client, pg, world  # noqa: F401
from tests.live_helpers import sql, sql_value
from tests.test_finance import fin, paid_booking  # noqa: F401


EXERCISE = {
    "sport": "Баскетбол", "name": "Броски", "description": "С пяти точек", "goal": "Точность",
    "sets": 3, "reps": 10, "duration_seconds": None, "rest_seconds": 30,
    "equipment": "Мяч", "difficulty": None, "technique": "Держите локоть под мячом",
    "common_mistakes": "Не заваливайте корпус", "warnings": None, "coach_comment": None,
}


def test_personal_homework_is_private_and_has_a_review_cycle(fin) -> None:
    coach, player, booking, _ = paid_booking(fin)
    other_coach, other_player, _, _ = paid_booking(fin, n=1)
    exercise = coach.ok("POST", "/api/exercises", json=EXERCISE)
    url = f"/api/personal-homework/booking/{booking['id']}"
    body = {"title": "Отработать бросок", "instructions": "Без спешки", "exercise_ids": [exercise["id"]], "due_at": None}

    assert player.call("POST", url, json=body).status_code == 403
    assert other_coach.call("GET", url).status_code == 404
    assert player.call("GET", f"/api/exercises/{exercise['id']}").status_code == 403
    assert coach.call("POST", url, json=body).json()["error"]["code"] == "session_not_completed"

    sql(fin.dsn, f"UPDATE bookings SET starts_at = {session_time.sql_wall_now()} - interval '2 hours' WHERE id = $1::uuid", booking["id"])
    coach.ok("POST", f"/api/bookings/{booking['id']}/complete")
    created = coach.ok("POST", url, json=body)
    assert created["status"] == "assigned" and created["exercises"][0]["technique"] == EXERCISE["technique"]
    assert player.ok("GET", url)["id"] == created["id"]
    assert player.ok("GET", f"/api/exercises/{exercise['id']}")["id"] == exercise["id"]
    assert other_player.call("GET", url).status_code == 404
    assert other_player.call("GET", f"/api/exercises/{exercise['id']}").status_code == 403
    assert coach.call("POST", url, json=body).json()["error"]["code"] == "homework_exists"

    homework_id = created["id"]
    assert coach.call("POST", f"/api/personal-homework/{homework_id}/submit", json={"report": "Сделал"}).status_code == 403
    submitted = player.ok("POST", f"/api/personal-homework/{homework_id}/submit", json={"report": "Сделал три подхода"})
    assert submitted["status"] == "submitted"
    assert player.call("POST", f"/api/personal-homework/{homework_id}/review", json={"decision": "accepted"}).status_code == 403
    assert coach.call("POST", f"/api/personal-homework/{homework_id}/review", json={"decision": "needs_revision"}).status_code == 400
    revised = coach.ok("POST", f"/api/personal-homework/{homework_id}/review", json={"decision": "needs_revision", "feedback": "Попробуйте ещё раз"})
    assert revised["status"] == "needs_revision"
    player.ok("POST", f"/api/personal-homework/{homework_id}/submit", json={"report": "Повторил упражнение"})
    accepted = coach.ok("POST", f"/api/personal-homework/{homework_id}/review", json={"decision": "accepted", "feedback": "Хорошо"})
    assert accepted["status"] == "accepted"
    assert player.call("POST", f"/api/personal-homework/{homework_id}/submit", json={"report": "Ещё"}).status_code == 409
    assert sql_value(fin.dsn, "SELECT count(*) FROM notifications WHERE category = 'personal_homework'") == 5


def test_attaching_a_plan_notifies_the_athlete_and_opens_only_assigned_exercises(fin) -> None:
    coach, player, booking, _ = paid_booking(fin)
    other_coach, other_player, _, _ = paid_booking(fin, n=1)
    exercise = coach.ok("POST", "/api/exercises", json=EXERCISE)
    plan = coach.ok("POST", "/api/plans", json={"sport": "Баскетбол", "name": "Точность броска"})
    coach.ok("POST", f"/api/plans/{plan['id']}/exercises", json={
        "exercise_id": exercise["id"], "section": "main", "order_index": 0,
        "sets": 3, "reps": 10, "duration_seconds": None, "rest_seconds": 30, "notes": None,
    })
    assert player.call("GET", f"/api/exercises/{exercise['id']}").status_code == 403
    assert other_coach.call("PATCH", f"/api/bookings/{booking['id']}/plan", json={"plan_id": plan["id"]}).status_code == 403
    coach.ok("PATCH", f"/api/bookings/{booking['id']}/plan", json={"plan_id": plan["id"]})
    assert player.ok("GET", f"/api/plans/{plan['id']}")["exercises"][0]["exercise_id"] == exercise["id"]
    assert player.ok("GET", f"/api/exercises/{exercise['id']}")["id"] == exercise["id"]
    assert other_player.call("GET", f"/api/exercises/{exercise['id']}").status_code == 403
    assert sql_value(fin.dsn, "SELECT count(*) FROM notifications WHERE category = 'session_plan'") == 1
