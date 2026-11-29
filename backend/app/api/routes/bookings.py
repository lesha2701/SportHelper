from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

import asyncpg
from fastapi import APIRouter, Depends, Request

from app.api.deps import get_current_user, get_db, get_settings_dep
from app.config import Settings
from app.core.exceptions import APIError, ForbiddenError, NotFoundError
from app.integrations.yookassa import YooKassaError
from app.repositories import booking_cancellations as cancellations_repo
from app.repositories import bookings as bookings_repo
from app.repositories import coach_listings as listings_repo
from app.repositories import coach_reviews as coach_reviews_repo
from app.repositories import match_attribution
from app.repositories import notifications as notifications_repo
from app.repositories import payments as payments_repo
from app.repositories import player_reviews as player_reviews_repo
from app.repositories import plans as plans_repo
from app.repositories import trainings as trainings_repo
from app.schemas.booking import (
    BookingIn,
    BookingMoneyOut,
    BookingOut,
    BookingPlanIn,
    CancelIn,
    CancellationOut,
    CancelPreviewOut,
    PaymentStartOut,
    PendingBookingOut,
    ReviewIn,
    ReviewOut,
    SessionCodeIn,
    SessionCodeOut,
    SessionProblemIn,
)
from app.services import booking_money as booking_money_service
from app.services import cancellations as cancellations_service
from app.services import match_offers as match_offers_service
from app.services import notifications as notifications_service
from app.services import payments as payments_service
from app.services import session_confirmation as session_confirmation_service
from app.services.accounts import ip_of

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


async def _to_out(conn: asyncpg.Connection, booking: dict, viewer_id: UUID) -> BookingOut:
    # A client from «Подобрать тренера» stays anonymous to the trainer until the first session is paid.
    hidden = viewer_id == booking["coach_user_id"] and await match_attribution.athlete_hidden(conn, booking["coach_user_id"], booking["athlete_user_id"])
    if hidden:
        booking = match_offers_service.hide_athlete(booking)
    if viewer_id != booking["coach_user_id"]:
        booking = {**booking, "match_percent": None}  # the platform's share is the trainer's business, not the athlete's
    review = await coach_reviews_repo.get_by_booking(conn, booking["id"])
    player_review = await player_reviews_repo.get_by_booking(conn, booking["id"])
    payment = await payments_repo.summary_for_booking(conn, booking["id"])
    cancellation = None
    if booking["status"] == "cancelled":
        row = await cancellations_repo.get_for_booking(conn, booking["id"])
        if row is not None:
            refund = await cancellations_service.refund_for_card(conn, row)
            cancellation = CancellationOut(
                cancelled_by_role=row["cancelled_by_role"],
                cancelled_at=row["created_at"],
                reason=row["reason"],
                policy=row["policy"],
                refund_percent=row["refund_percent"],
                # a payment returned after an unpaid cancellation is told with its own amount
                refund_amount_kopecks=row["refund_kopecks"] if row["refund_id"] is not None or refund is None else refund["amount_kopecks"],
                refund_status=cancellations_service.refund_status_of(refund),
            )
    return BookingOut(
        **booking,
        can_cancel=bookings_repo.can_cancel(booking),
        has_started=bookings_repo.has_started(booking),
        cancellation=cancellation,
        session_confirmation=await session_confirmation_service.view_for(conn, booking, viewer_id),
        payment_status=payments_service.payment_status_of(booking, payment),
        paid_at=payment["paid_at"] if payment and payment["status"] in ("paid", "partially_refunded", "refunded") else None,
        is_completed=bookings_repo.is_completed(booking),
        has_review=review is not None,
        has_player_review=player_review is not None,
        from_match=booking.get("match_offer_id") is not None,
        athlete_hidden=hidden,
    )


@router.post("", response_model=BookingOut)
async def create_booking(
    payload: BookingIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingOut:
    listing = await listings_repo.get_listing(conn, payload.listing_id)
    if listing is None or not listing["is_listed"] or not await listings_repo.is_public(conn, payload.listing_id):
        raise NotFoundError("listing not found or not listed")
    if listing["coach_user_id"] == user["id"]:
        raise APIError("cannot book yourself", code="self_booking", status_code=400)
    if payload.format == "online" and not listing["offers_online"]:
        raise APIError("coach does not offer this format", code="format_not_offered", status_code=400)
    if payload.format == "offline" and not listing["offers_offline"]:
        raise APIError("coach does not offer this format", code="format_not_offered", status_code=400)

    if await match_attribution.has_open_first_session(conn, listing["coach_user_id"], user["id"]):
        raise APIError(
            "У вас уже есть неоплаченная первая тренировка с этим тренером. Оплатите её или отмените, потом запишитесь снова.",
            code="match_booking_open", status_code=409,
        )
    open_slots = await listings_repo.compute_open_slots(
        conn, payload.listing_id, payload.starts_at.date(), payload.starts_at.date()
    )
    if not any(s["starts_at"] == payload.starts_at for s in open_slots):
        raise APIError("slot is not open", code="slot_unavailable", status_code=409)

    booking = await bookings_repo.create_booking(
        conn,
        listing_id=payload.listing_id,
        coach_user_id=listing["coach_user_id"],
        athlete_user_id=user["id"],
        starts_at=payload.starts_at,
        duration_minutes=listing["session_duration_minutes"],
        format=payload.format,
        price_per_session=listing["price_per_session"],
        currency=listing["currency"],
        athlete_notes=payload.athlete_notes,
    )
    if booking is None:
        raise APIError("slot was just booked by someone else", code="slot_unavailable", status_code=409)
    # The first session with a client from «Подобрать тренера» (from any listing of that trainer, the catalogue included) carries the raised share.
    if await match_attribution.claim(conn, booking) is not None:
        booking = await bookings_repo.get_booking(conn, booking["id"])
    await notifications_service.schedule_booking_requested_notification(conn, booking)
    return await _to_out(conn, booking, user["id"])


@router.get("/me", response_model=list[BookingOut])
async def list_my_bookings(
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> list[BookingOut]:
    bookings = await bookings_repo.list_for_athlete(conn, user["id"])
    return [await _to_out(conn, b, user["id"]) for b in bookings]


@router.get("/coach/pending", response_model=list[PendingBookingOut])
async def list_pending_bookings(
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> list[PendingBookingOut]:
    rows = await bookings_repo.list_pending_for_coach(conn, user["id"])
    return [PendingBookingOut(**(match_offers_service.hide_athlete(row) if row.get("athlete_hidden") else row)) for row in rows]


@router.get("/coach", response_model=list[BookingOut])
async def list_coach_bookings(
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> list[BookingOut]:
    bookings = await bookings_repo.list_for_coach(conn, user["id"])
    return [await _to_out(conn, b, user["id"]) for b in bookings]


@router.get("/coach/by-training/{training_id}", response_model=BookingOut)
async def get_coach_booking_by_training(
    training_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingOut:
    """The caller's own confirmed booking behind a personal training — what
    the coach's session screen needs to offer "Тренировка проведена" and the
    player review. Only ever returns a booking where the caller is the coach."""
    booking = await bookings_repo.get_for_coach_by_training(conn, training_id, user["id"])
    if booking is None:
        raise NotFoundError("no confirmed booking of yours for this training")
    return await _to_out(conn, booking, user["id"])


@router.patch("/{booking_id}/plan", response_model=BookingOut)
async def set_booking_plan(
    booking_id: UUID,
    payload: BookingPlanIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingOut:
    """Lets the coach pick which of their own training plans to use for a
    confirmed booking's session — stored on the linked Training, which the
    athlete already sees plan details for when they open it (same as any
    other training with a plan)."""
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None:
        raise NotFoundError("booking not found")
    if booking["coach_user_id"] != user["id"]:
        raise ForbiddenError("you can only set the plan on your own bookings")
    if booking["training_id"] is None:
        raise APIError("booking has no session yet — confirm it first", code="booking_not_confirmed", status_code=409)
    if booking["status"] != "confirmed" or booking["training_status"] == "cancelled":
        raise APIError("занятие отменено", code="booking_not_confirmed", status_code=409)
    if payload.plan_id is not None:
        plan = await plans_repo.get_plan(conn, payload.plan_id)
        if plan is None or plan["owner_id"] != user["id"]:
            raise NotFoundError("plan not found")
    if booking["training_plan_id"] != payload.plan_id:
        if conn is None:  # In-memory repository used by API contract tests.
            await trainings_repo.update_training(conn, booking["training_id"], plan_id=payload.plan_id)
        else:
            async with conn.transaction():
                await trainings_repo.update_training(conn, booking["training_id"], plan_id=payload.plan_id)
                await notifications_repo.create_or_reschedule(
                    conn, user_id=booking["athlete_user_id"], category="session_plan",
                    title="План занятия обновлён",
                    body="Тренер подготовил план занятия. Откройте тренировку, чтобы посмотреть упражнения."
                    if payload.plan_id else "Тренер изменил план занятия.",
                    entity_type="training", entity_id=booking["training_id"],
                    send_at=datetime.now(timezone.utc), dedup_key=f"session_plan:{booking_id}:{uuid4()}",
                )
    updated = await bookings_repo.get_booking(conn, booking_id)
    return await _to_out(conn, updated, user["id"])


@router.post("/{booking_id}/confirm", response_model=BookingOut)
async def confirm_booking(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingOut:
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None:
        raise NotFoundError("booking not found")
    if booking["coach_user_id"] != user["id"]:
        raise ForbiddenError("you can only confirm your own bookings")
    if booking.get("match_offer_id") is not None and not get_settings_dep().payments_enabled:
        # The first session of a client from the matching is paid in the app; with the payment off it could not be.
        raise APIError("Онлайн-оплата сейчас выключена: подтвердить запись из подбора нельзя.", code="payments_unavailable", status_code=409)
    confirmed = await bookings_repo.confirm_booking(conn, booking_id=booking_id, coach_user_id=user["id"])
    if confirmed is None:
        raise APIError("booking is no longer pending", code="booking_not_pending", status_code=409)
    await notifications_service.schedule_booking_decided_notification(
        conn, confirmed, outcome="confirmed", payable=get_settings_dep().payments_enabled
    )
    return await _to_out(conn, confirmed, user["id"])


async def _own_booking_for_payment(conn: asyncpg.Connection, booking_id: UUID, user: dict) -> dict:
    booking = await bookings_repo.get_booking(conn, booking_id)
    # Someone else's booking looks exactly like a missing one.
    if booking is None or booking["athlete_user_id"] != user["id"]:
        raise NotFoundError("booking not found")
    return booking


@router.post("/{booking_id}/pay", response_model=PaymentStartOut)
async def pay_for_booking(
    booking_id: UUID,
    request: Request,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> PaymentStartOut:
    """The athlete pressed «Оплатить эту тренировку»: returns the ЮKassa page to send them to."""
    booking = await _own_booking_for_payment(conn, booking_id, user)
    attempt = await payments_service.start_payment(conn, settings, booking=booking, user=user, ip=ip_of(request, settings))
    return PaymentStartOut(confirmation_url=attempt["confirmation_url"])


@router.post("/{booking_id}/payment/sync", response_model=BookingOut)
async def sync_booking_payment(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> BookingOut:
    """Checks with ЮKassa how the booking's payment ended (the athlete has just come back from the payment page)."""
    booking = await _own_booking_for_payment(conn, booking_id, user)
    try:
        await payments_service.refresh_booking_payment(conn, settings, booking_id)
    except YooKassaError as exc:
        raise APIError("Не удалось проверить оплату. Попробуйте ещё раз.", code="payment_provider_error", status_code=502) from exc
    return await _to_out(conn, booking, user["id"])


@router.post("/{booking_id}/decline", response_model=BookingOut)
async def decline_booking(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingOut:
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None:
        raise NotFoundError("booking not found")
    if booking["coach_user_id"] != user["id"]:
        raise ForbiddenError("you can only decline your own bookings")
    declined = await bookings_repo.decline_booking(conn, booking_id=booking_id, coach_user_id=user["id"])
    if declined is None:
        raise APIError("booking is no longer pending", code="booking_not_pending", status_code=409)
    await notifications_service.schedule_booking_decided_notification(conn, declined, outcome="declined")
    return await _to_out(conn, declined, user["id"])


@router.get("/{booking_id}/money", response_model=BookingMoneyOut)
async def booking_money(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingMoneyOut:
    """The money history of the booking: the payment and every refund with its amount and state (athlete and trainer of the booking)."""
    return BookingMoneyOut(**await booking_money_service.history(conn, booking_id, user["id"]))


@router.get("/{booking_id}/cancel-preview", response_model=CancelPreviewOut)
async def preview_cancel_booking(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> CancelPreviewOut:
    """What cancelling the booking right now would mean (so the screen can say «Вернём 100%» or «Деньги не вернутся» before the button)."""
    _, plan = await cancellations_service.preview(conn, settings, booking_id, user)
    return CancelPreviewOut(
        booking_id=booking_id,
        cancelled_by_role=plan.role,
        policy=plan.policy,
        hours_before_start=float(plan.hours_before_start),
        free_cancel_until=plan.free_cancel_until,
        paid_kopecks=plan.paid_kopecks,
        refund_percent=plan.refund_percent,
        refund_kopecks=plan.refund_kopecks,
        trainer_keeps_payment=plan.trainer_keeps_payment,
    )


@router.post("/{booking_id}/cancel", response_model=BookingOut)
async def cancel_booking(
    booking_id: UUID,
    payload: CancelIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> BookingOut:
    """Cancels a confirmed booking by the rule in docs/refunds-api.md; the money goes back by itself. Repeating the call changes nothing."""
    booking, _ = await cancellations_service.cancel(conn, settings, booking_id=booking_id, user=user, reason=payload.reason)
    return await _to_out(conn, booking, user["id"])


@router.post("/{booking_id}/reviews", response_model=ReviewOut)
async def review_booking(
    booking_id: UUID,
    payload: ReviewIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> ReviewOut:
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None:
        raise NotFoundError("booking not found")
    if booking["athlete_user_id"] != user["id"]:
        raise ForbiddenError("you can only review your own bookings")
    if not bookings_repo.is_completed(booking):
        raise APIError("booking is not completed yet", code="booking_not_completed", status_code=409)
    if await coach_reviews_repo.get_by_booking(conn, booking_id) is not None:
        raise APIError("this booking already has a review", code="already_reviewed", status_code=409)

    review = await coach_reviews_repo.create_review(
        conn,
        booking_id=booking_id,
        coach_user_id=booking["coach_user_id"],
        athlete_user_id=user["id"],
        rating=payload.rating,
        text=payload.text,
    )
    if review is None:
        raise APIError("this booking already has a review", code="already_reviewed", status_code=409)
    return ReviewOut(**review)


@router.post("/{booking_id}/complete", response_model=BookingOut)
async def complete_booking_session(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> BookingOut:
    """The coach marks the session as conducted ("Тренировка проведена"):
    the linked training becomes 'completed', which opens reviews for both
    sides, and the athlete is asked to review the coach. Repeating it is
    harmless and doesn't send a second request."""
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None:
        raise NotFoundError("booking not found")
    if booking["coach_user_id"] != user["id"]:
        raise ForbiddenError("only the coach of this session can mark it as conducted")
    if booking["status"] != "confirmed" or booking["training_id"] is None:
        raise APIError("only a confirmed booking can be marked as conducted", code="booking_not_confirmed", status_code=409)
    if booking["training_status"] == "cancelled":
        raise APIError("this session was cancelled", code="session_cancelled", status_code=409)
    if not bookings_repo.has_started(booking):
        raise APIError("the session has not started yet", code="session_not_started", status_code=409)
    if booking.get("match_offer_id") is not None and payments_service.payment_status_of(booking, await payments_repo.summary_for_booking(conn, booking_id)) not in ("paid", "refund_pending"):
        raise APIError(
            "Эта запись из подбора не оплачена в приложении: отметить тренировку проведённой нельзя.", code="payment_required", status_code=409
        )
    # The coach's word is recorded, but it does not open the trainer's money: the athlete's confirmation, the athlete's code or the 48 hours
    # do (docs/session-confirmation.md, TR-06).
    await session_confirmation_service.mark_by_coach(conn, booking_id)
    if booking["training_status"] == "completed":
        return await _to_out(conn, booking, user["id"])  # a repeat, or a session marked from the calendar before that road was closed

    await trainings_repo.update_training(conn, booking["training_id"], status="completed")
    updated = await bookings_repo.get_booking(conn, booking_id)
    await notifications_service.schedule_review_requested_notification(conn, updated)
    return await _to_out(conn, updated, user["id"])


@router.post("/{booking_id}/player-review", response_model=ReviewOut)
async def review_player(
    booking_id: UUID,
    payload: ReviewIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
) -> ReviewOut:
    """The coach's review of the athlete after a conducted session. Visible to
    coaches who have a booking with that athlete (see players.py)."""
    booking = await bookings_repo.get_booking(conn, booking_id)
    if booking is None:
        raise NotFoundError("booking not found")
    if booking["coach_user_id"] != user["id"]:
        raise ForbiddenError("you can only review athletes you trained yourself")
    if not bookings_repo.is_completed(booking):
        raise APIError("booking is not completed yet", code="booking_not_completed", status_code=409)
    if await player_reviews_repo.get_by_booking(conn, booking_id) is not None:
        raise APIError("this booking already has a review", code="already_reviewed", status_code=409)

    review = await player_reviews_repo.create_review(
        conn,
        booking_id=booking_id,
        coach_user_id=user["id"],
        athlete_user_id=booking["athlete_user_id"],
        rating=payload.rating,
        text=payload.text,
    )
    if review is None:
        raise APIError("this booking already has a review", code="already_reviewed", status_code=409)
    return ReviewOut(**review)


# --- confirming that the session took place (docs/session-confirmation.md) ---------------------------------------------------------

@router.post("/{booking_id}/session/confirm", response_model=BookingOut)
async def confirm_session_by_athlete(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> BookingOut:
    """The athlete confirms that the session took place (after its end). Closes the window; the trainer's money may be released. Repeat-safe."""
    await session_confirmation_service.confirm_by_athlete(conn, settings, booking_id, user)
    booking = await bookings_repo.get_booking(conn, booking_id)
    assert booking is not None
    return await _to_out(conn, booking, user["id"])


@router.post("/{booking_id}/session/code", response_model=SessionCodeOut)
async def issue_session_code(
    booking_id: UUID,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> SessionCodeOut:
    """A new one-time code for the athlete of an in-person session that has begun. Shown only in this answer; the previous code stops working."""
    issued = await session_confirmation_service.issue_code(conn, settings, booking_id, user)
    return SessionCodeOut(**issued)


@router.post("/{booking_id}/session/code/verify", response_model=BookingOut)
async def verify_session_code(
    booking_id: UUID,
    payload: SessionCodeIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> BookingOut:
    """The coach enters the athlete's code: right — the session is confirmed; wrong — counted, five wrong entries lock the code."""
    await session_confirmation_service.verify_code(conn, settings, booking_id, user, payload.code)
    booking = await bookings_repo.get_booking(conn, booking_id)
    assert booking is not None
    return await _to_out(conn, booking, user["id"])


@router.post("/{booking_id}/session/problem", response_model=BookingOut)
async def report_session_problem(
    booking_id: UUID,
    payload: SessionProblemIn,
    user: dict = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> BookingOut:
    """Either side reports a problem (a no-show, a session that did not happen) while the window is open: the trainer's money is frozen
    and an administrator decides."""
    await session_confirmation_service.report_problem(conn, settings, booking_id, user, kind=payload.kind, text=payload.text)
    booking = await bookings_repo.get_booking(conn, booking_id)
    assert booking is not None
    return await _to_out(conn, booking, user["id"])
