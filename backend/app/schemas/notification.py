from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

# Categories a person may switch off in the settings...
PreferenceCategory = Literal[
    "training_reminder", "task_deadline", "new_training", "new_match", "new_task",
    "booking_requested", "booking_decided", "review_requested", "training_nudge",
    "chat_booking", "chat_team",
    "session_plan", "personal_homework",
]
# All notification categories, including transactional money and administrator review alerts.
# Transactional alerts have no preference switch, but appear in the notification feed.
NotificationCategory = Literal[
    "training_reminder", "task_deadline", "new_training", "new_match", "new_task",
    "booking_requested", "booking_decided", "review_requested", "training_nudge",
    "payment_update", "earning_update", "withdrawal_update", "finance_admin", "coach_application_admin", "contest",
    "chat_booking", "chat_team", "match_offer", "match_offer_reply", "post_review", "post_comment",
    "session_plan", "personal_homework",
]

NOTIFICATION_CATEGORIES: tuple[PreferenceCategory, ...] = (
    "training_reminder",
    "task_deadline",
    "new_training",
    "new_match",
    "new_task",
    "booking_requested",
    "booking_decided",
    "review_requested",
    "training_nudge",
    "chat_booking",
    "chat_team",
    "session_plan",
    "personal_homework",
)


class NotificationPreferenceOut(BaseModel):
    category: PreferenceCategory
    enabled: bool


class NotificationPreferenceIn(BaseModel):
    category: PreferenceCategory
    enabled: bool


class NotificationPreferencesUpdateIn(BaseModel):
    preferences: list[NotificationPreferenceIn]


class NotificationOut(BaseModel):
    id: UUID
    category: NotificationCategory
    title: str
    body: str
    entity_type: str
    entity_id: UUID
    send_at: datetime
    read_at: datetime | None = Field(default=None)
