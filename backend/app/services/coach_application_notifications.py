"""Private admin review alerts, queued atomically with a reviewable application."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import asyncpg

from app.config import Settings
from app.repositories import coach_applications
from app.repositories import notifications
from app.repositories import users

CATEGORY = "coach_application_admin"


def is_review_admin(user: dict[str, Any] | None, settings: Settings) -> bool:
    return bool(user and user.get("email") and user.get("email_verified_at")
                and not user.get("is_banned") and user.get("deleted_at") is None
                and user["email"].lower() in settings.admin_emails_list)


async def schedule_review(
    conn: asyncpg.Connection, user: dict[str, Any], settings: Settings, *, submission: str = "initial"
) -> None:
    if not settings.admin_emails_list or not user.get("email_verified_at"):
        return
    application = await coach_applications.get_for_user(conn, user["id"])
    if not application or application["status"] != "pending":
        return
    name = " ".join(part for part in (user.get("first_name"), user.get("last_name")) if part)
    title = "Тренер ждёт проверки" if submission == "initial" else "Тренер дополнил заявку"
    body = f"{name} · {application['sport']}. " + (
        "Поступила новая заявка на регистрацию. Посмотрите анкету в админ-панели."
        if submission == "initial" else "Заявка снова на проверке. Посмотрите изменения в админ-панели."
    )
    for admin_id in await users.list_review_admin_ids(conn, settings.admin_emails_list):
        await notifications.create_or_reschedule(
            conn, user_id=admin_id, category=CATEGORY, title=title, body=body,
            entity_type="coach_application", entity_id=application["id"],
            send_at=datetime.now(timezone.utc),
            dedup_key=f"{CATEGORY}:{application['id']}:{submission}:{admin_id}",
        )
