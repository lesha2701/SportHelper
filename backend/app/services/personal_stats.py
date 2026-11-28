"""Calendar and saved-workout totals for one athlete, on the platform clock."""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.core import session_time
from app.schemas.stats import PersonalOverviewOut, WeeklyTrainingOut, WorkoutContentsOut, WorkoutExerciseFrequencyOut


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _is_held(row: dict[str, Any], now: datetime) -> bool:
    if row['status'] == 'cancelled':
        return False
    if row['status'] == 'completed' or row['workout_finished_at'] is not None:
        return True
    end = datetime.combine(row['training_date'], row['start_time'], tzinfo=timezone.utc)
    return end + timedelta(minutes=row['duration_minutes']) <= now


def build_overview(rows: list[dict[str, Any]], *, now: datetime | None = None) -> PersonalOverviewOut:
    wall_now = session_time.wall_now() if now is None else now
    today = wall_now.date()
    month_start = today.replace(day=1)
    previous_month_start = (month_start - timedelta(days=1)).replace(day=1)
    current_week = _week_start(today)
    first_graph_week = current_week - timedelta(weeks=7)

    completed = [row for row in rows if _is_held(row, wall_now)]
    weeks: Counter[date] = Counter()
    week_minutes: Counter[date] = Counter()
    active_days: set[date] = set()
    total_minutes = this_month = previous_month = 0
    workout_sessions = exercises_done = sets_done = reps = seconds = 0
    volume_kg = meters = 0.0
    exercise_frequency: Counter[str] = Counter()
    exercise_names: dict[str, str] = {}

    for row in completed:
        day = row['training_date']
        minutes = row['duration_minutes']
        week = _week_start(day)
        weeks[week] += 1
        week_minutes[week] += minutes
        total_minutes += minutes
        if day >= month_start and day <= today:
            this_month += 1
            active_days.add(day)
        elif previous_month_start <= day < month_start:
            previous_month += 1

        if row['workout_finished_at'] is None or not row['workout_data']:
            continue
        data = row['workout_data']
        if isinstance(data, str):
            data = json.loads(data)
        session_has_sets = False
        for exercise in data.get('exercises', []):
            done = [item for item in exercise.get('sets', []) if item.get('done') is True]
            if not done:
                continue
            session_has_sets = True
            exercises_done += 1
            sets_done += len(done)
            name = str(exercise.get('name', '')).strip()
            if name:
                key = name.casefold()
                exercise_frequency[key] += 1
                exercise_names.setdefault(key, name)
            metric = exercise.get('metric', 'reps')
            for item in done:
                if metric == 'time':
                    seconds += int(item.get('seconds') or 0)
                elif metric == 'distance':
                    meters += float(item.get('meters') or 0)
                else:
                    count = int(item.get('reps') or 0)
                    reps += count
                    volume_kg += count * float(item.get('weight_kg') or 0)
        if session_has_sets:
            workout_sessions += 1

    streak = 0
    cursor = current_week if weeks[current_week] else current_week - timedelta(weeks=1)
    while weeks[cursor]:
        streak += 1
        cursor -= timedelta(weeks=1)

    # Include quiet weeks in the average, but do not penalise someone who
    # registered less than eight weeks ago for weeks before their first session.
    first_week = min(weeks) if weeks else current_week
    window_weeks = min(8, max(1, (current_week - first_week).days // 7 + 1))
    recent_count = sum(weeks[first_graph_week + timedelta(weeks=offset)] for offset in range(8))
    weekly = [
        WeeklyTrainingOut(week_start=first_graph_week + timedelta(weeks=offset),
                          sessions=weeks[first_graph_week + timedelta(weeks=offset)],
                          minutes=week_minutes[first_graph_week + timedelta(weeks=offset)])
        for offset in range(8)
    ]
    top_exercises = [
        WorkoutExerciseFrequencyOut(name=exercise_names[key], sessions=count)
        for key, count in exercise_frequency.most_common(5)
    ]
    return PersonalOverviewOut(
        completed_count=len(completed), total_minutes=total_minutes,
        average_duration_minutes=round(total_minutes / len(completed)) if completed else 0,
        average_per_week=round(recent_count / window_weeks, 1),
        active_days_this_month=len(active_days), this_month_count=this_month,
        previous_month_count=previous_month, weekly_streak=streak, weekly=weekly,
        workout=WorkoutContentsOut(sessions=workout_sessions, exercises=exercises_done,
                                   sets=sets_done, reps=reps, volume_kg=round(volume_kg, 1),
                                   seconds=seconds, meters=round(meters, 1), top_exercises=top_exercises),
    )
