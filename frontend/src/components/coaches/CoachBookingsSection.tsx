// frontend/src/components/coaches/CoachBookingsSection.tsx
import { useEffect, useState, type ReactNode } from "react";
import { listCoachBookings } from "../../api/bookings";
import { ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useChatUnread } from "../../hooks/useChatUnread";
import { BookingChatButton } from "../chat/BookingChatButton";
import { ChatScreen } from "../chat/ChatScreen";
import { StateScreen } from "../StateScreen";
import type { Booking } from "../../types/booking";
import profileStyles from "../profile/profile.module.css";
import styles from "./coaches.module.css";
import { CancelBooking, CancellationNote } from "./CancelBooking";
import { SessionConfirmation } from "./SessionConfirmation";
import { CoachSessionActions } from "./CoachSessionActions";
import { MatchBookingNote } from "./MatchBookingNote";
import { PlanPickerModal } from "./PlanPickerModal";
import { PlayerPublicProfileScreen } from "./PlayerPublicProfileScreen";
import { TrainingDetail } from "../trainings/TrainingDetail";
import { TitleWithBack } from "../shared/BackArrow";

const formatDate = (iso: string) =>
  new Date(iso).toLocaleString("ru-RU", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });

function BookingCard({
  booking,
  statusBadge,
  showPlanRow,
  token,
  onChange,
  onOpenPlayer,
  onOpenPlan,
  onOpenTraining,
  unread,
  onOpenChat,
}: {
  booking: Booking;
  statusBadge: ReactNode;
  showPlanRow: boolean;
  token: string;
  onChange: (updated: Booking) => void;
  onOpenPlayer: (userId: string) => void;
  onOpenPlan: (booking: Booking) => void;
  onOpenTraining: (trainingId: string) => void;
  unread: number;
  onOpenChat: (booking: Booking) => void;
}) {
  return (
    <div className={`${profileStyles.card} ${styles.bookingCard}`}>
      <div className={styles.bookingCardTop}>
        <div>
          {booking.athleteHidden ? (
            <strong className={styles.bookingAthleteName}>{booking.athleteFullName}</strong>
          ) : (
            <button type="button" className={styles.bookingAthleteName} onClick={() => onOpenPlayer(booking.athleteUserId)}>
              {booking.athleteFullName}
            </button>
          )}
          {booking.listingTitle && <p className={profileStyles.subtitle}>{booking.listingTitle}</p>}
          <p className={profileStyles.subtitle}>
            {formatDate(booking.startsAt)} · {booking.format === "online" ? "Онлайн" : "Очно"}
          </p>
        </div>
        {statusBadge}
      </div>
      <MatchBookingNote side="coach" fromMatch={booking.fromMatch ?? false} hidden={booking.athleteHidden} percent={booking.matchPercent ?? null} />
      {booking.athleteNotes && <p className={styles.bookingNotes}>Пожелания: {booking.athleteNotes}</p>}
      {showPlanRow && (
        <div className={styles.bookingPlanRow}>
          <span className={styles.bookingPlanLabel}>
            <small>План занятия</small>
            {booking.trainingPlanName || "Пока не подготовлен"}
          </span>
          <button type="button" className={styles.bookingPlanAction} onClick={() => onOpenPlan(booking)}>
            {booking.trainingPlanName ? "Изменить план" : "Выбрать из библиотеки"}
          </button>
        </div>
      )}
      {booking.status === "confirmed" && booking.trainingId && (
        <button type="button" className={profileStyles.buttonSecondary} onClick={() => onOpenTraining(booking.trainingId!)}>
          Открыть занятие{booking.trainingStatus === "completed" ? " и задание" : " и план"}
        </button>
      )}
      <CoachSessionActions token={token} booking={booking} onChange={onChange} />
      <SessionConfirmation token={token} booking={booking} side="coach" onChange={onChange} />
      <CancelBooking token={token} booking={booking} side="coach" onCancelled={onChange} />
      <CancellationNote cancellation={booking.cancellation} side="coach" />
      <BookingChatButton booking={booking} label="Чат с игроком" unread={unread} onOpen={() => onOpenChat(booking)} />
    </div>
  );
}

/** The coach's own session list — who is booked and when. Separate from
 * IncomingBookingsScreen (pending requests needing accept/decline) and
 * from MyBookingsSection (the athlete-side "Мои брони"): this shows
 * confirmed/past/declined bookings from the coach's side, with the
 * athlete's name instead of the coach's. */
export function CoachBookingsSection({ token, onBack }: { token: string; onBack: () => void }) {
  const [state, setState] = useState<{ status: "loading" } | { status: "error"; message: string } | { status: "ready"; bookings: Booking[] }>({
    status: "loading",
  });
  const [planPickerFor, setPlanPickerFor] = useState<Booking | null>(null);
  const [viewingPlayerId, setViewingPlayerId] = useState<string | null>(null);
  const [chatFor, setChatFor] = useState<Booking | null>(null);
  const [openTrainingId, setOpenTrainingId] = useState<string | null>(null);
  const { state: authState } = useAuth();
  const myUserId = authState.status === "ready" ? authState.user.id : "";
  const { unread, refresh: refreshUnread } = useChatUnread(token);

  useEffect(() => {
    listCoachBookings(token)
      .then((bookings) => setState({ status: "ready", bookings }))
      .catch((err: unknown) => setState({ status: "error", message: err instanceof ApiError ? err.message : "Не удалось загрузить записи" }));
  }, [token]);

  const updateBooking = (updated: Booking) => {
    if (state.status !== "ready") return;
    setState({ status: "ready", bookings: state.bookings.map((b) => (b.id === updated.id ? updated : b)) });
  };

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

  if (viewingPlayerId) {
    return <PlayerPublicProfileScreen token={token} playerUserId={viewingPlayerId} onBack={() => setViewingPlayerId(null)} />;
  }

  if (openTrainingId) {
    return <TrainingDetail token={token} trainingId={openTrainingId} canEdit={false} onBack={() => setOpenTrainingId(null)} onEdit={() => {}} />;
  }

  if (state.status === "loading") return <StateScreen kind="loading" title="Загрузка записей…" />;
  if (state.status === "error") return <StateScreen kind="error" title="Не удалось загрузить записи" description={state.message} />;

  const upcoming = state.bookings.filter((b) => !b.isCompleted && b.status === "confirmed");
  const past = state.bookings.filter((b) => b.isCompleted);
  const declinedOrExpired = state.bookings.filter((b) => b.status === "declined" || b.status === "expired");
  const cancelled = state.bookings.filter((b) => b.status === "cancelled");

  return (
    <div className={profileStyles.screen}>
      <TitleWithBack onBack={onBack}>
        <h1 className={profileStyles.pageHeading}>Записи</h1>
      </TitleWithBack>

      <h2 className={profileStyles.title}>Предстоящие</h2>
      {upcoming.length === 0 && <p className={profileStyles.subtitle}>Нет предстоящих записей.</p>}
      {upcoming.map((b) => (
        <BookingCard
          key={b.id}
          booking={b}
          statusBadge={
            <span className={styles.bookingStatus}>
              {b.paymentStatus === "paid"
                ? "Подтверждена · оплачена"
                : b.paymentStatus === "not_required"
                  ? "Подтверждена"
                  : "Подтверждена · ждёт оплаты"}
            </span>
          }
          showPlanRow
          token={token}
          onChange={updateBooking}
          onOpenPlayer={setViewingPlayerId}
          onOpenPlan={setPlanPickerFor}
          onOpenTraining={setOpenTrainingId}
          unread={unread.booking[b.id] ?? 0}
          onOpenChat={setChatFor}
        />
      ))}

      <h2 className={profileStyles.title}>Прошедшие</h2>
      {past.length === 0 && <p className={profileStyles.subtitle}>Пока нет прошедших записей.</p>}
      {past.map((b) => (
        <BookingCard
          key={b.id}
          booking={b}
          statusBadge={<span className={styles.bookingStatusMuted}>{b.hasReview ? "Есть отзыв" : "Завершена"}</span>}
          showPlanRow
          token={token}
          onChange={updateBooking}
          onOpenPlayer={setViewingPlayerId}
          onOpenPlan={setPlanPickerFor}
          onOpenTraining={setOpenTrainingId}
          unread={unread.booking[b.id] ?? 0}
          onOpenChat={setChatFor}
        />
      ))}

      {declinedOrExpired.length > 0 && (
        <>
          <h2 className={profileStyles.title}>Отклонённые</h2>
          {declinedOrExpired.map((b) => (
            <BookingCard
              key={b.id}
              booking={b}
              statusBadge={
                <span className={styles.bookingStatusMuted}>
                  {b.status === "declined" ? "Отклонена вами" : "Истекла — не рассмотрена вовремя"}
                </span>
              }
              showPlanRow={false}
              token={token}
              onChange={updateBooking}
              onOpenPlayer={setViewingPlayerId}
              onOpenPlan={setPlanPickerFor}
              onOpenTraining={setOpenTrainingId}
              unread={unread.booking[b.id] ?? 0}
              onOpenChat={setChatFor}
            />
          ))}
        </>
      )}

      {cancelled.length > 0 && (
        <>
          <h2 className={profileStyles.title}>Отменённые</h2>
          {cancelled.map((b) => (
            <BookingCard
              key={b.id}
              booking={b}
              statusBadge={<span className={styles.bookingStatusMuted}>{b.cancellation?.cancelledByRole === "coach" ? "Отменена вами" : "Отменена игроком"}</span>}
              showPlanRow={false}
              token={token}
              onChange={updateBooking}
              onOpenPlayer={setViewingPlayerId}
              onOpenPlan={setPlanPickerFor}
              onOpenTraining={setOpenTrainingId}
              unread={unread.booking[b.id] ?? 0}
              onOpenChat={setChatFor}
            />
          ))}
        </>
      )}

      {planPickerFor && (
        <PlanPickerModal
          token={token}
          booking={planPickerFor}
          onClose={() => setPlanPickerFor(null)}
          onSaved={(updated) => {
            updateBooking(updated);
            setPlanPickerFor(updated);
          }}
        />
      )}
    </div>
  );
}
