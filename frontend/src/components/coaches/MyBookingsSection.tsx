// frontend/src/components/coaches/MyBookingsSection.tsx
import { ProBadge } from "../shared/ProBadge";
import { syncBookingPayment } from "../../api/payments";
import { BookingPayment } from "./BookingPayment";
import { MatchBookingNote } from "./MatchBookingNote";
import { useEffect, useRef, useState } from "react";
import { listMyBookings, reviewBooking } from "../../api/bookings";
import { ApiError } from "../../api/client";
import { navigateApp } from "../../appNav";
import { useAuth } from "../../context/AuthContext";
import { useChatUnread } from "../../hooks/useChatUnread";
import { BookingChatButton } from "../chat/BookingChatButton";
import { ChatScreen } from "../chat/ChatScreen";
import { StateScreen } from "../StateScreen";
import { TrainingDetail } from "../trainings/TrainingDetail";
import { CoachPublicProfileScreen } from "./CoachPublicProfileScreen";
import { ListingPublicProfileScreen } from "./ListingPublicProfileScreen";
import { BookingFlow } from "./BookingFlow";
import type { Booking } from "../../types/booking";
import type { CoachListingProfile } from "../../types/coachListing";
import profileStyles from "../profile/profile.module.css";
import styles from "./coaches.module.css";
import { CancelBooking, CancellationNote } from "./CancelBooking";
import { SessionConfirmation } from "./SessionConfirmation";
import { ReviewModal } from "./ReviewModal";
import { TitleWithBack } from "../shared/BackArrow";

type CoachView =
  | { screen: "profile"; coachUserId: string }
  | { screen: "listing"; listingId: string; coachUserId: string }
  | { screen: "booking"; listing: CoachListingProfile }
  | { screen: "confirmed"; booking: Booking };

function CoachNameButton({ booking, onOpen }: { booking: Booking; onOpen: (coachUserId: string) => void }) {
  return (
    <button
      type="button"
      className={styles.bookingAthleteName}
      onClick={(e) => {
        e.stopPropagation();
        onOpen(booking.coachUserId);
      }}
    >
      {booking.coachFullName}
      {booking.coachIsPro && <ProBadge />}
    </button>
  );
}

const formatDate = (iso: string) =>
  new Date(iso).toLocaleString("ru-RU", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });

export function MyBookingsSection({
  token,
  onBack,
  reviewBookingId,
  focusBookingId,
}: {
  token: string;
  onBack: () => void;
  /** Opens this booking's review form right away (from a "leave a review" notification). */
  reviewBookingId?: string;
  /** Opened from a booking-status notification: a confirmed booking opens its training, any other is highlighted. */
  focusBookingId?: string;
}) {
  const [state, setState] = useState<{ status: "loading" } | { status: "error"; message: string } | { status: "ready"; bookings: Booking[] }>({
    status: "loading",
  });
  const [reviewing, setReviewing] = useState<Booking | null>(null);
  const [openTrainingId, setOpenTrainingId] = useState<string | null>(null);
  const [coachView, setCoachView] = useState<CoachView | null>(null);
  const [chatFor, setChatFor] = useState<Booking | null>(null);
  const { state: authState } = useAuth();
  const myUserId = authState.status === "ready" ? authState.user.id : "";
  const { unread, refresh: refreshUnread } = useChatUnread(token);

  const focusHandledRef = useRef(false);
  useEffect(() => {
    if (!focusBookingId || focusHandledRef.current || state.status !== "ready") return;
    focusHandledRef.current = true;
    const target = state.bookings.find((b) => b.id === focusBookingId);
    // A booking still waiting for payment stays on this list (its «Оплатить» button is the point of the visit).
    const settled = target?.paymentStatus === "paid" || target?.paymentStatus === "not_required";
    if (target?.status === "confirmed" && target.trainingId && settled) setOpenTrainingId(target.trainingId);
  }, [focusBookingId, state]);

  const updateBooking = (updated: Booking) =>
    setState((current) => (current.status === "ready" ? { status: "ready", bookings: current.bookings.map((b) => (b.id === updated.id ? updated : b)) } : current));

  const focusProps = (b: Booking) =>
    b.id === focusBookingId
      ? {
          ref: (el: HTMLDivElement | null) => el?.scrollIntoView({ block: "center" }),
          style: { outline: "2px solid var(--color-primary)" } as const,
        }
      : {};

  const reviewPromptedRef = useRef(false);
  useEffect(() => {
    if (!reviewBookingId || reviewPromptedRef.current || state.status !== "ready") return;
    reviewPromptedRef.current = true;
    const target = state.bookings.find((b) => b.id === reviewBookingId);
    if (target && target.isCompleted && !target.hasReview) setReviewing(target);
  }, [reviewBookingId, state]);

  useEffect(() => {
    listMyBookings(token)
      .then((bookings) => {
        setState({ status: "ready", bookings });
        // A payment page was opened for these: ask how it ended (the notification from the bank may not have arrived yet).
        for (const booking of bookings.filter((b) => b.status === "confirmed" && b.paymentStatus === "processing")) {
          syncBookingPayment(token, booking.id)
            .then((fresh) =>
              setState((current) =>
                current.status === "ready" ? { status: "ready", bookings: current.bookings.map((b) => (b.id === fresh.id ? fresh : b)) } : current,
              ),
            )
            .catch(() => undefined);
        }
      })
      .catch((err: unknown) => setState({ status: "error", message: err instanceof ApiError ? err.message : "Не удалось загрузить брони" }));
  }, [token]);

  if (coachView?.screen === "profile") {
    return (
      <CoachPublicProfileScreen
        token={token}
        coachUserId={coachView.coachUserId}
        onBack={() => setCoachView(null)}
        onOpenListing={(listingId) => setCoachView({ screen: "listing", listingId, coachUserId: coachView.coachUserId })}
      />
    );
  }

  if (chatFor) {
    return (
      <ChatScreen
        token={token}
        target={{ kind: "booking", id: chatFor.id }}
        myUserId={myUserId}
        onBack={() => {
          setChatFor(null);
          refreshUnread();
        }}
      />
    );
  }

  if (coachView?.screen === "listing") {
    return (
      <ListingPublicProfileScreen
        token={token}
        listingId={coachView.listingId}
        onBack={() => setCoachView({ screen: "profile", coachUserId: coachView.coachUserId })}
        onBook={(listing) => setCoachView({ screen: "booking", listing })}
      />
    );
  }

  if (coachView?.screen === "booking") {
    return (
      <BookingFlow
        token={token}
        listing={coachView.listing}
        onBack={() => setCoachView({ screen: "listing", listingId: coachView.listing.id, coachUserId: coachView.listing.coachUserId })}
        onBooked={(booking) => setCoachView({ screen: "confirmed", booking })}
      />
    );
  }

  if (coachView?.screen === "confirmed") {
    return (
      <div className={profileStyles.screen}>
        <div className={profileStyles.card}>
          <h2 className={profileStyles.title}>Заявка отправлена!</h2>
          <p className={profileStyles.subtitle}>
            Ждите подтверждения от тренера — статус появится здесь же, в «Мои брони».
          </p>
          <button
            type="button"
            className={profileStyles.buttonPrimary}
            onClick={() => {
              setCoachView(null);
              listMyBookings(token).then((bookings) => setState({ status: "ready", bookings }));
            }}
          >
            К моим броням
          </button>
        </div>
      </div>
    );
  }

  if (openTrainingId) {
    // canEdit=false: this training's schedule is driven by the booking, not
    // something the athlete should be able to change independently from it.
    return (
      <TrainingDetail
        token={token}
        trainingId={openTrainingId}
        canEdit={false}
        onBack={() => setOpenTrainingId(null)}
        onEdit={() => {}}
      />
    );
  }

  if (state.status === "loading") return <StateScreen kind="loading" title="Загрузка броней…" />;
  if (state.status === "error") return <StateScreen kind="error" title="Не удалось загрузить брони" description={state.message} />;

  const pending = state.bookings.filter((b) => b.status === "pending");
  const upcoming = state.bookings.filter((b) => !b.isCompleted && b.status === "confirmed");
  const past = state.bookings.filter((b) => b.isCompleted);
  const declinedOrExpired = state.bookings.filter((b) => b.status === "declined" || b.status === "expired");
  const cancelled = state.bookings.filter((b) => b.status === "cancelled");

  return (
    <div className={profileStyles.screen}>
      <TitleWithBack onBack={onBack}>
        <h1 className={profileStyles.pageHeading}>Мои брони</h1>
      </TitleWithBack>

      {pending.length > 0 && (
        <>
          <h2 className={profileStyles.title}>Ожидают подтверждения</h2>
          {pending.map((b) => (
            <div className={`${profileStyles.card} ${styles.bookingCard}`} key={b.id} {...focusProps(b)}>
              <div className={styles.bookingCardTop}>
                <div>
                  <CoachNameButton booking={b} onOpen={(coachUserId) => setCoachView({ screen: "profile", coachUserId })} />
                  {b.listingTitle && <p className={profileStyles.subtitle}>{b.listingTitle}</p>}
                  <p className={profileStyles.subtitle}>{formatDate(b.startsAt)}</p>
                </div>
                <span className={styles.bookingStatus}>Ожидает тренера</span>
              </div>
            </div>
          ))}
        </>
      )}

      <p className={profileStyles.subtitle}>
        Отзыв о тренере можно оставить после занятия — когда тренер отметит его проведённым или когда пройдёт время занятия.
      </p>

      <h2 className={profileStyles.title}>Предстоящие</h2>
      {upcoming.length === 0 && (
        <div className={profileStyles.card}>
          <p className={profileStyles.subtitle}>Нет предстоящих броней.</p>
          <button type="button" className={profileStyles.buttonPrimary} onClick={() => navigateApp({ kind: "tab", tab: "coaches" })}>
            Найти тренера
          </button>
        </div>
      )}
      {upcoming.map((b) => (
        <div
          className={`${profileStyles.card} ${styles.bookingCard}`}
          key={b.id}
          ref={focusProps(b).ref}
          style={{ ...(b.trainingId ? { cursor: "pointer" } : {}), ...(focusProps(b).style ?? {}) }}
          onClick={() => b.trainingId && setOpenTrainingId(b.trainingId)}
        >
          <div className={styles.bookingCardTop}>
            <div>
              <CoachNameButton booking={b} onOpen={(coachUserId) => setCoachView({ screen: "profile", coachUserId })} />
              {b.listingTitle && <p className={profileStyles.subtitle}>{b.listingTitle}</p>}
              <p className={profileStyles.subtitle}>{formatDate(b.startsAt)}</p>
            </div>
            <span className={styles.bookingStatus}>Подтверждена</span>
          </div>
          <div className={styles.bookingPlanRow}>
            <span className={styles.bookingPlanLabel}><small>План вашего занятия</small>{b.trainingPlanName || "Тренер пока готовит программу"}</span>
            {b.trainingId && <button type="button" className={styles.bookingPlanAction} onClick={(e) => { e.stopPropagation(); setOpenTrainingId(b.trainingId); }}>Открыть занятие</button>}
          </div>
          <MatchBookingNote side="athlete" fromMatch={b.fromMatch ?? false} paid={b.paymentStatus === "paid" || b.paymentStatus === "refund_pending"} />
          <BookingPayment token={token} booking={b} />
          <SessionConfirmation token={token} booking={b} side="athlete" onChange={updateBooking} />
          <CancelBooking token={token} booking={b} side="athlete" onCancelled={updateBooking} />
          <BookingChatButton booking={b} label="Чат с тренером" unread={unread.booking[b.id] ?? 0} onOpen={() => setChatFor(b)} />
        </div>
      ))}

      <h2 className={profileStyles.title}>Прошедшие</h2>
      {past.length === 0 && <p className={profileStyles.subtitle}>Пока нет прошедших броней.</p>}
      {past.map((b) => (
        <div
          className={`${profileStyles.card} ${styles.bookingCard}`}
          key={b.id}
          ref={focusProps(b).ref}
          style={{ ...(b.trainingId ? { cursor: "pointer" } : {}), ...(focusProps(b).style ?? {}) }}
          onClick={() => b.trainingId && setOpenTrainingId(b.trainingId)}
        >
          <div className={styles.bookingCardTop}>
            <div>
              <CoachNameButton booking={b} onOpen={(coachUserId) => setCoachView({ screen: "profile", coachUserId })} />
              {b.listingTitle && <p className={profileStyles.subtitle}>{b.listingTitle}</p>}
              <p className={profileStyles.subtitle}>{formatDate(b.startsAt)}</p>
            </div>
            {b.hasReview ? (
              <span className={styles.bookingStatus}>Есть отзыв</span>
            ) : (
              <button
                type="button"
                className={profileStyles.buttonSecondary}
                onClick={(e) => {
                  e.stopPropagation();
                  setReviewing(b);
                }}
              >
                Оставить отзыв
              </button>
            )}
          </div>
          {b.trainingId && <div className={styles.bookingPlanRow}>
            <span className={styles.bookingPlanLabel}><small>После занятия</small>{b.trainingPlanName || "План и домашнее задание"}</span>
            <button type="button" className={styles.bookingPlanAction} onClick={(e) => { e.stopPropagation(); setOpenTrainingId(b.trainingId); }}>Открыть занятие и задание</button>
          </div>}
          <SessionConfirmation token={token} booking={b} side="athlete" onChange={updateBooking} />
          <BookingChatButton booking={b} label="Чат с тренером" unread={unread.booking[b.id] ?? 0} onOpen={() => setChatFor(b)} />
        </div>
      ))}

      {declinedOrExpired.length > 0 && (
        <>
          <h2 className={profileStyles.title}>Отклонённые</h2>
          {declinedOrExpired.map((b) => (
            <div className={`${profileStyles.card} ${styles.bookingCard}`} key={b.id} {...focusProps(b)}>
              <div className={styles.bookingCardTop}>
                <div>
                  <CoachNameButton booking={b} onOpen={(coachUserId) => setCoachView({ screen: "profile", coachUserId })} />
                  {b.listingTitle && <p className={profileStyles.subtitle}>{b.listingTitle}</p>}
                  <p className={profileStyles.subtitle}>{formatDate(b.startsAt)}</p>
                </div>
                <span className={styles.bookingStatusMuted}>
                  {b.status === "declined" ? "Отклонена тренером" : "Истекла — тренер не ответил"}
                </span>
              </div>
            </div>
          ))}
        </>
      )}

      {cancelled.length > 0 && (
        <>
          <h2 className={profileStyles.title}>Отменённые</h2>
          {cancelled.map((b) => (
            <div className={`${profileStyles.card} ${styles.bookingCard}`} key={b.id} {...focusProps(b)}>
              <div className={styles.bookingCardTop}>
                <div>
                  <CoachNameButton booking={b} onOpen={(coachUserId) => setCoachView({ screen: "profile", coachUserId })} />
                  {b.listingTitle && <p className={profileStyles.subtitle}>{b.listingTitle}</p>}
                  <p className={profileStyles.subtitle}>{formatDate(b.startsAt)}</p>
                </div>
                <span className={styles.bookingStatusMuted}>Отменена</span>
              </div>
              <CancellationNote cancellation={b.cancellation} side="athlete" />
            </div>
          ))}
        </>
      )}

      {reviewing && (
        <ReviewModal
          title={`Отзыв о тренере ${reviewing.coachFullName}`}
          hint="Оцените занятие и, если хотите, напишите пару слов — это поможет другим игрокам."
          submit={(input) => reviewBooking(token, reviewing.id, input)}
          onClose={() => setReviewing(null)}
          onSubmitted={() => {
            setReviewing(null);
            // Re-fetch so hasReview flips and the button becomes the "Есть отзыв" badge.
            listMyBookings(token).then((bookings) => setState({ status: "ready", bookings }));
          }}
        />
      )}
    </div>
  );
}
