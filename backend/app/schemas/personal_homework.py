from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class HomeworkCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    instructions: str | None = Field(default=None, max_length=2000)
    due_at: datetime | None = None
    exercise_ids: list[UUID] = Field(min_length=1, max_length=10)


class HomeworkSubmitIn(BaseModel):
    report: str = Field(min_length=2, max_length=2000)


class HomeworkReviewIn(BaseModel):
    decision: Literal["accepted", "needs_revision"]
    feedback: str | None = Field(default=None, max_length=2000)


class HomeworkExerciseOut(BaseModel):
    exercise_id: UUID
    name: str
    sets: int | None
    reps: int | None
    duration_seconds: int | None
    rest_seconds: int | None
    description: str | None
    technique: str | None
    common_mistakes: str | None
    warnings: str | None
    photo_file_id: UUID | None
    video_file_id: UUID | None


class HomeworkOut(BaseModel):
    id: UUID
    booking_id: UUID
    title: str
    instructions: str | None
    due_at: datetime | None
    status: Literal["assigned", "submitted", "needs_revision", "accepted"]
    athlete_report: str | None
    coach_feedback: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    created_at: datetime
    exercises: list[HomeworkExerciseOut]
