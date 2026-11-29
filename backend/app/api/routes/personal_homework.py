"""Homework for a single booked personal session; never grants access to a whole coach library."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_db
from app.core.exceptions import APIError, ForbiddenError, NotFoundError
from app.repositories import bookings as bookings_repo
from app.repositories import exercises as exercises_repo
from app.repositories import notifications as notifications_repo
from app.repositories import personal_homework as homework_repo
from app.schemas.personal_homework import HomeworkCreateIn, HomeworkExerciseOut, HomeworkOut, HomeworkReviewIn, HomeworkSubmitIn

router = APIRouter(prefix="/api/personal-homework", tags=["personal-homework"])


async def _booking_for_member(conn: asyncpg.Connection, booking_id: UUID, user_id: UUID) -> dict:
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None or user_id not in (booking["coach_user_id"], booking["athlete_user_id"]):
        raise NotFoundError("booking not found")
    return booking


async def _out(conn: asyncpg.Connection, homework: dict) -> HomeworkOut:
    items = await homework_repo.exercises(conn, homework["id"])
    return HomeworkOut(**homework, exercises=[HomeworkExerciseOut(**item) for item in items])


async def _notify(conn: asyncpg.Connection, *, user_id: UUID, training_id: UUID, key: str, title: str, body: str) -> None:
    await notifications_repo.create_or_reschedule(
        conn, user_id=user_id, category="personal_homework", title=title, body=body,
        entity_type="training", entity_id=training_id, send_at=datetime.now(timezone.utc), dedup_key=key,
    )


@router.get("/booking/{booking_id}", response_model=HomeworkOut | None)
async def get_for_booking(
    booking_id: UUID, user: dict = Depends(get_current_user), conn: asyncpg.Connection = Depends(get_db),
) -> HomeworkOut | None:
    await _booking_for_member(conn, booking_id, user["id"])
    homework = await homework_repo.get_for_booking(conn, booking_id)
    return await _out(conn, homework) if homework else None


@router.post("/booking/{booking_id}", response_model=HomeworkOut, status_code=201)
async def create_homework(
    booking_id: UUID, payload: HomeworkCreateIn, user: dict = Depends(get_current_user), conn: asyncpg.Connection = Depends(get_db),
) -> HomeworkOut:
    if len(set(payload.exercise_ids)) != len(payload.exercise_ids):
        raise APIError("выберите каждое упражнение один раз", code="duplicate_exercises", status_code=400)
    if not payload.title.strip():
        raise APIError("укажите название задания", code="title_required", status_code=400)
    if payload.due_at and payload.due_at.astimezone(timezone.utc) <= datetime.now(timezone.utc):
        raise APIError("срок должен быть в будущем", code="invalid_due_at", status_code=400)
    async with conn.transaction():
        await bookings_repo.lock_booking(conn, booking_id)
        booking = await _booking_for_member(conn, booking_id, user["id"])
        if booking["coach_user_id"] != user["id"]:
            raise ForbiddenError("only this session's coach can assign homework")
        if booking["status"] != "confirmed" or booking["training_status"] != "completed" or not booking["training_id"]:
            raise APIError("сначала отметьте занятие проведённым", code="session_not_completed", status_code=409)
        if await homework_repo.get_for_booking(conn, booking_id):
            raise APIError("задание для этого занятия уже создано", code="homework_exists", status_code=409)
        for exercise_id in payload.exercise_ids:
            exercise = await exercises_repo.get_exercise(conn, exercise_id)
            if exercise is None or exercise["owner_id"] != user["id"]:
                raise NotFoundError("exercise not found")
        homework = await homework_repo.create(
            conn, booking_id=booking_id, title=payload.title.strip(),
            instructions=payload.instructions.strip() if payload.instructions else None,
            due_at=payload.due_at, exercise_ids=payload.exercise_ids, coach_id=user["id"],
        )
        await _notify(
            conn, user_id=booking["athlete_user_id"], training_id=booking["training_id"],
            key=f"personal_homework:assigned:{homework['id']}", title="Новое домашнее задание",
            body="Тренер назначил упражнения после занятия. Откройте тренировку, чтобы посмотреть задание.",
        )
    return await _out(conn, homework)


@router.post("/{homework_id}/submit", response_model=HomeworkOut)
async def submit_homework(
    homework_id: UUID, payload: HomeworkSubmitIn, user: dict = Depends(get_current_user), conn: asyncpg.Connection = Depends(get_db),
) -> HomeworkOut:
    if len(payload.report.strip()) < 2:
        raise APIError("расскажите, как прошло выполнение", code="report_required", status_code=400)
    async with conn.transaction():
        homework = await homework_repo.get(conn, homework_id)
        if homework is None:
            raise NotFoundError("homework not found")
        booking = await _booking_for_member(conn, homework["booking_id"], user["id"])
        if booking["athlete_user_id"] != user["id"]:
            raise ForbiddenError("only the athlete can submit homework")
        updated = await homework_repo.submit(conn, homework_id, payload.report.strip())
        if updated is None:
            raise APIError("задание уже отправлено", code="homework_not_submittable", status_code=409)
        await _notify(
            conn, user_id=booking["coach_user_id"], training_id=booking["training_id"],
            key=f"personal_homework:submitted:{homework_id}:{updated['submitted_at'].isoformat()}",
            title="Спортсмен отправил задание", body="Откройте занятие, чтобы посмотреть отчёт и дать обратную связь.",
        )
    return await _out(conn, updated)


@router.post("/{homework_id}/review", response_model=HomeworkOut)
async def review_homework(
    homework_id: UUID, payload: HomeworkReviewIn, user: dict = Depends(get_current_user), conn: asyncpg.Connection = Depends(get_db),
) -> HomeworkOut:
    feedback = payload.feedback.strip() if payload.feedback else None
    if payload.decision == "needs_revision" and not feedback:
        raise APIError("укажите, что нужно исправить", code="feedback_required", status_code=400)
    async with conn.transaction():
        homework = await homework_repo.get(conn, homework_id)
        if homework is None:
            raise NotFoundError("homework not found")
        booking = await _booking_for_member(conn, homework["booking_id"], user["id"])
        if booking["coach_user_id"] != user["id"]:
            raise ForbiddenError("only the coach can review homework")
        updated = await homework_repo.review(conn, homework_id, payload.decision, feedback)
        if updated is None:
            raise APIError("задание ещё не отправлено", code="homework_not_submitted", status_code=409)
        await _notify(
            conn, user_id=booking["athlete_user_id"], training_id=booking["training_id"],
            key=f"personal_homework:reviewed:{homework_id}:{updated['reviewed_at'].isoformat()}",
            title="Тренер проверил задание",
            body="Задание принято." if payload.decision == "accepted" else "Тренер попросил доработать задание.",
        )
    return await _out(conn, updated)
