from __future__ import annotations

from datetime import date, datetime, time, timezone

from app.services.personal_stats import build_overview


NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def row(day: date, *, start: time = time(10), minutes: int = 60, status: str = "scheduled",
        finished: bool = False, exercises: list | None = None) -> dict:
    return {
        "training_date": day, "start_time": start, "duration_minutes": minutes,
        "status": status, "workout_finished_at": NOW if finished else None,
        "workout_data": {"exercises": exercises or []} if finished else None,
    }


def test_counts_held_and_finished_sessions_but_not_future_or_cancelled() -> None:
    overview = build_overview([
        row(date(2026, 11, 29), start=time(13)),
        row(date(2026, 11, 29), start=time(10), minutes=90),
        row(date(2026, 11, 28), status="cancelled"),
        row(date(2026, 11, 20), minutes=30, finished=True),
        row(date(2026, 11, 30), status="completed"),
    ], now=NOW)

    assert overview.completed_count == 3
    assert overview.total_minutes == 180
    assert overview.average_duration_minutes == 60
    assert overview.this_month_count == 2
    assert overview.active_days_this_month == 2


def test_month_comparison_weekly_chart_and_streak_allow_current_week_gap() -> None:
    overview = build_overview([
        row(date(2026, 11, 3)), row(date(2026, 11, 11)), row(date(2026, 11, 18)),
        row(date(2026, 10, 30)), row(date(2026, 11, 25), status="cancelled"),
    ], now=NOW)

    assert overview.this_month_count == 3
    assert overview.previous_month_count == 1
    assert overview.weekly_streak == 4
    assert len(overview.weekly) == 8
    assert overview.weekly[-1].sessions == 0
    assert overview.average_per_week == 0.8


def test_completed_workout_totals_only_done_sets() -> None:
    overview = build_overview([row(date(2026, 11, 20), finished=True, exercises=[
        {"name": "Приседание", "metric": "reps", "sets": [
            {"done": True, "reps": 10, "weight_kg": 30},
            {"done": False, "reps": 100, "weight_kg": 30},
        ]},
        {"name": "Бег", "metric": "distance", "sets": [{"done": True, "meters": 1200}]},
        {"name": "Планка", "metric": "time", "sets": [{"done": True, "seconds": 90}]},
    ])], now=NOW)

    assert overview.workout.sessions == 1
    assert overview.workout.exercises == 3
    assert overview.workout.sets == 3
    assert overview.workout.reps == 10
    assert overview.workout.volume_kg == 300
    assert overview.workout.meters == 1200
    assert overview.workout.seconds == 90
    assert [item.name for item in overview.workout.top_exercises] == ["Приседание", "Бег", "Планка"]
