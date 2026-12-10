"""The single background asyncio task for the whole app (no Redis/Celery,
per the project spec). Runs one tick every `background_task_interval_seconds`
for as long as the FastAPI process is alive: sends due notifications
(retrying failed ones with backoff), flips overdue task assignments, and
purges files past their soft-delete retention window.

Team invites are intentionally not touched here — they're already gated by
`expires_at` wherever they're read or used, so there's no separate "expired"
state to close. Likewise there is nothing to sweep for "incomplete uploads":
a `files` row is only ever inserted after a successful upload, so no
`status = 'uploading'` row is ever left dangling.
"""
from __future__ import annotations

import asyncio
import html
import logging
import httpx
from datetime import datetime, timedelta, timezone

import asyncpg
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.bot.deeplink import build_site_url
from app.config import Settings
from app.services.coach_application_notifications import CATEGORY as REVIEW_CATEGORY, is_review_admin
from app.integrations.yandex_disk import YandexDiskClient, YandexDiskError
from app.repositories import admin_users as admin_users_repo
from app.repositories import auth_tokens as auth_tokens_repo
from app.repositories import bookings as bookings_repo
from app.repositories import files as files_repo
from app.repositories import notifications as notifications_repo
from app.repositories import vk_notifications as vk_repo
from app.repositories import rate_limits as rate_limits_repo
from app.repositories import sessions as sessions_repo
from app.repositories import tasks as tasks_repo
from app.repositories import trainings as trainings_repo
from app.repositories import users as users_repo
from app.repositories import coach_listings as coach_listings_repo
from app.services import email as email_service
from app.services import email_templates
from app.services import reconcile as reconcile_service
from app.services import notifications as notifications_service
from app.services import push as push_service
from app.services import nudges as nudges_service
from app.services.vk import VKDeliveryError, send_message as send_vk_message

logger = logging.getLogger("teamflow.background")

# Money events are also e-mailed: a trainer who never linked Telegram and is not looking at the site would otherwise not learn that
# a player paid. Best effort and once only - a mail problem never blocks, delays or repeats anything.
EMAILED_CATEGORIES = frozenset({"payment_update", "earning_update", "withdrawal_update", "finance_admin"})
NOTIFICATION_LINK_LABELS = {
    REVIEW_CATEGORY: "Проверить заявки тренеров",
    "contest": "Открыть конкурс",
    "booking_requested": "Открыть заявку",
    "booking_decided": "Открыть запись",
    "training_reminder": "Открыть тренировку",
}


def _notification_link_label(category: str) -> str:
    return NOTIFICATION_LINK_LABELS.get(category, "Открыть в SportArena")


def _notification_url(notification: dict, settings: Settings) -> str:
    if notification["category"] == REVIEW_CATEGORY:
        return build_site_url(settings.app_base_url, {}, path="/admin/coaches")
    if notification["category"] == "contest" and notification.get("entity_type") == "contest_admin":
        return build_site_url(settings.app_base_url, {"contest": str(notification["entity_id"])}, path="/admin/contests")
    if notification["category"] == "contest":
        return build_site_url(settings.app_base_url, {}, path=f"/contests/{notification['entity_id']}")
    return build_site_url(settings.app_base_url, {
        "open": notification["category"], "id": str(notification["entity_id"])
    })


async def _email_copy(user: dict, notification: dict, settings: Settings) -> None:
    if notification["category"] not in EMAILED_CATEGORIES or not user.get("email") or not user.get("email_verified_at"):
        return
    try:
        mail = email_templates.money_notification_email(settings, user["email"], user.get("first_name") or "", notification["title"], notification["body"])
        await email_service.send_email(mail, settings)
    except Exception:  # noqa: BLE001 - e-mail is a courtesy copy; the bell and the books are the record
        logger.exception("Could not e-mail notification %s", notification["id"])

BOOKING_EXPIRY_HOURS = 24


async def send_due_notifications(conn: asyncpg.Connection, bot: Bot | None, settings: Settings) -> None:
    due = await notifications_repo.list_due(conn)
    for notification in due:
        if not await notifications_repo.is_enabled(conn, notification["user_id"], notification["category"]):
            await notifications_repo.mark_cancelled(conn, notification["id"])
            continue

        user = await users_repo.get_by_id(conn, notification["user_id"])
        if user is None or user.get("deleted_at") is not None or user.get("is_banned"):
            await notifications_repo.mark_cancelled(conn, notification["id"])
            continue

        if (notification["category"] == REVIEW_CATEGORY or notification.get("entity_type") == "contest_admin") and not is_review_admin(user, settings):
            await notifications_repo.mark_cancelled(conn, notification["id"])
            continue

        # Courtesy copies belong to the event, not to each Telegram delivery attempt.
        # A retry must never send the same e-mail or phone push again.
        if notification["attempts"] == 0:
            await _email_copy(user, notification, settings)
            await push_service.push_notification(conn, notification, settings)
            if settings.vk_active and user.get("vk_id") is not None:
                await vk_repo.enqueue(conn, notification["id"])

        # Telegram is an optional extra channel. A user who never linked it
        # (or a server without a bot) still sees every notification in the
        # app's bell, which is fed straight from this table - so there is
        # nothing to deliver, and the row is simply marked as handled.
        if bot is None or user["telegram_id"] is None:
            await notifications_repo.mark_sent(conn, notification["id"])
            continue

        text = f"<b>{html.escape(notification['title'])}</b>\n{html.escape(notification['body'])}"
        keyboard = None
        if settings.app_base_url:
            url = _notification_url(notification, settings)
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text=_notification_link_label(notification["category"]), url=url)]]
            )
        try:
            await bot.send_message(chat_id=user["telegram_id"], text=text, reply_markup=keyboard)
        except (TelegramAPIError, OSError, asyncio.TimeoutError) as exc:
            # Do not put exception text in the database: a transport exception can
            # contain the request URL, including the bot token or proxy credentials.
            error = type(exc).__name__
            logger.warning("Telegram delivery failed for notification %s (%s)", notification["id"], error)
            if isinstance(exc, (TelegramForbiddenError, TelegramBadRequest)):
                # The person blocked/stopped the bot, or Telegram rejected the
                # destination. Repeating the same request will not fix that.
                await notifications_repo.mark_failed(conn, notification["id"], error)
                continue
            attempts = notification["attempts"] + 1
            if attempts >= settings.notification_max_attempts:
                await notifications_repo.mark_failed(conn, notification["id"], error)
            else:
                next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=settings.notification_retry_delay_seconds)
                await notifications_repo.mark_retry(conn, notification["id"], next_attempt_at, error)
        else:
            await notifications_repo.mark_sent(conn, notification["id"])


async def send_due_vk_notifications(conn: asyncpg.Connection, settings: Settings) -> None:
    if not settings.vk_active:
        return
    for delivery in await vk_repo.list_due(conn):
        notification_id = delivery["notification_id"]
        if (delivery["vk_id"] is None or delivery["deleted_at"] is not None or delivery["is_banned"]
                or not await notifications_repo.is_enabled(conn, delivery["user_id"], delivery["category"])):
            await vk_repo.mark_final(conn, notification_id, "cancelled")
            continue
        if (delivery["category"] == REVIEW_CATEGORY or delivery.get("entity_type") == "contest_admin") and not is_review_admin(
            await users_repo.get_by_id(conn, delivery["user_id"]), settings
        ):
            await vk_repo.mark_final(conn, notification_id, "cancelled")
            continue
        message = f'{delivery["title"]}\n\n{delivery["body"]}'
        keyboard = None
        if settings.app_base_url:
            url = _notification_url(delivery, settings)
            keyboard = {
                "inline": True,
                "buttons": [[{
                    "action": {
                        "type": "open_link",
                        "label": _notification_link_label(delivery["category"]),
                        "link": url,
                    }
                }]],
            }
        try:
            await send_vk_message(settings, delivery["vk_id"], message, str(notification_id), keyboard=keyboard)
        except (VKDeliveryError, httpx.HTTPError, OSError, asyncio.TimeoutError, ValueError) as exc:
            error = f"VK_{exc.code}" if isinstance(exc, VKDeliveryError) and exc.code is not None else type(exc).__name__
            if isinstance(exc, VKDeliveryError) and exc.code in {7, 15, 901, 914}:
                await vk_repo.mark_final(conn, notification_id, "failed", error)
            elif delivery["attempts"] + 1 >= settings.notification_max_attempts:
                await vk_repo.mark_final(conn, notification_id, "failed", error)
            else:
                next_at = datetime.now(timezone.utc) + timedelta(seconds=settings.notification_retry_delay_seconds)
                await vk_repo.mark_retry(conn, notification_id, next_at, error)
            logger.warning("VK delivery failed for notification %s (%s)", notification_id, error)
        else:
            await vk_repo.mark_sent(conn, notification_id)


async def sweep_overdue_tasks(conn: asyncpg.Connection) -> None:
    count = await tasks_repo.sweep_overdue(conn)
    if count:
        logger.info("Marked %d task assignment(s) overdue", count)


async def sweep_expired_blocks(conn: asyncpg.Connection) -> None:
    """Temporary blocks that ran out stop applying at once (the user row is read with the current time);
    this tidies the flag and the history record."""
    released = await admin_users_repo.lift_expired(conn)
    if released:
        logger.info("Released %d account(s) whose temporary block expired", released)


async def sweep_attendance(conn: asyncpg.Connection) -> None:
    """Trainings that took place without anyone opening the attendance screen still
    count their members as present (see trainings_repo.initialize_held_attendance)."""
    added = await trainings_repo.initialize_held_attendance(conn)
    if added:
        logger.info("Marked %d member(s) present on trainings that took place", added)


async def sweep_expired_bookings(conn: asyncpg.Connection) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=BOOKING_EXPIRY_HOURS)
    expired = await bookings_repo.sweep_expired(conn, older_than=cutoff)
    for booking in expired:
        try:
            await notifications_service.schedule_booking_decided_notification(conn, booking, outcome="expired")
        except Exception:  # noqa: BLE001 - one bad notification must never strand the rest of the batch or tick
            logger.exception(
                "Failed to schedule expiry notification for booking %s", booking["id"]
            )
    if expired:
        logger.info("Auto-declined %d expired booking request(s)", len(expired))


async def purge_soft_deleted_files(conn: asyncpg.Connection, settings: Settings) -> None:
    if not settings.yandex_disk_oauth_token:
        return
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.soft_delete_retention_days)
    purgeable = await files_repo.list_purgeable(conn, cutoff)
    if not purgeable:
        return

    client = YandexDiskClient(settings)
    for file_record in purgeable:
        try:
            await client.delete(file_record["disk_path"])
            if file_record.get("thumb_disk_path"):
                await client.delete(file_record["thumb_disk_path"])
        except YandexDiskError as exc:
            logger.error("Failed to delete a retained file %s from Yandex.Disk: %s", file_record["id"], exc)
            continue
        try:
            await files_repo.hard_delete(conn, file_record["id"])
        except asyncpg.PostgresError:
            logger.exception("Could not remove the record of purged file %s; will retry", file_record["id"])
            continue
        logger.info("Purged retained file %s", file_record["id"])


# Checking who needs a nudge is a (cheap but non-trivial) query over all users;
# the send window is hours wide, so there's no need to run it on every 30s tick.
_NUDGE_CHECK_EVERY = timedelta(minutes=10)
_last_nudge_check: datetime | None = None


async def schedule_training_nudges(conn: asyncpg.Connection, settings: Settings) -> None:
    global _last_nudge_check
    now = datetime.now(timezone.utc)
    if _last_nudge_check is not None and now - _last_nudge_check < _NUDGE_CHECK_EVERY:
        return
    _last_nudge_check = now
    try:
        await nudges_service.schedule_training_nudges(conn, settings, now=now)
    except Exception:  # noqa: BLE001 - nudges are optional; they must never block real notifications
        logger.exception("Failed to schedule training nudges")


async def purge_stale_auth_data(conn: asyncpg.Connection) -> None:
    """Expired sessions and spent/expired one-time links are dead weight."""
    sessions = await sessions_repo.purge_expired(conn)
    tokens = await auth_tokens_repo.purge_expired(conn)
    hits = await rate_limits_repo.purge_old(conn)
    if sessions or tokens:
        logger.info("Purged %d stale session(s) and %d one-time token(s) (%d rate-limit rows)", sessions, tokens, hits)


async def process_account_deletions(conn: asyncpg.Connection, settings: Settings) -> None:
    """Anonymises accounts whose deletion grace period has passed. Rows are
    kept (only personal data is erased) so that bookings, reviews and any
    financial records are never removed by cascade."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.account_deletion_grace_days)
    for user_id in await users_repo.list_due_for_deletion(conn, older_than=cutoff):
        try:
            await users_repo.anonymize(conn, user_id)
            logger.info("Anonymised user %s after deletion request", user_id)
        except Exception:  # noqa: BLE001 - one bad account must not block the rest
            logger.exception("Failed to anonymise user %s", user_id)


_AUTH_CLEANUP_EVERY = timedelta(hours=1)
_last_auth_cleanup: datetime | None = None


async def run_account_maintenance(conn: asyncpg.Connection, settings: Settings) -> None:
    global _last_auth_cleanup
    now = datetime.now(timezone.utc)
    if _last_auth_cleanup is not None and now - _last_auth_cleanup < _AUTH_CLEANUP_EVERY:
        return
    _last_auth_cleanup = now
    await purge_stale_auth_data(conn)
    await coach_listings_repo.purge_old_views(conn)
    await process_account_deletions(conn, settings)


async def run_tick(pool: asyncpg.Pool, bot: Bot | None, settings: Settings) -> None:
    async with pool.acquire() as conn:
        await sweep_overdue_tasks(conn)
        await sweep_attendance(conn)
        await sweep_expired_blocks(conn)
        await sweep_expired_bookings(conn)
        await schedule_training_nudges(conn, settings)
        await reconcile_service.run_finance_tick(conn, settings)
        await send_due_notifications(conn, bot, settings)
        await send_due_vk_notifications(conn, settings)
        await purge_soft_deleted_files(conn, settings)
        await run_account_maintenance(conn, settings)


async def run_background_loop(pool: asyncpg.Pool, bot: Bot | None, settings: Settings) -> None:
    logger.info("Background task loop started (interval=%ss)", settings.background_task_interval_seconds)
    try:
        while True:
            try:
                await run_tick(pool, bot, settings)
            except Exception:  # noqa: BLE001 - one bad tick must never kill the loop
                logger.exception("Background task tick failed")
            await asyncio.sleep(settings.background_task_interval_seconds)
    except asyncio.CancelledError:
        logger.info("Background task loop stopped")
        raise
    finally:
        if bot is not None:
            await bot.session.close()
