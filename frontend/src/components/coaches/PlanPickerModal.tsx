import { useEffect, useState } from "react";
import { getPlan, listMyPlans } from "../../api/plans";
import { setBookingPlan } from "../../api/bookings";
import { ApiError } from "../../api/client";
import { StateScreen } from "../StateScreen";
import type { Booking } from "../../types/booking";
import type { Plan } from "../../types/plan";
import profileStyles from "../profile/profile.module.css";
import styles from "./coaches.module.css";

/** Preview and attach a library plan to a booked personal session. */
export function PlanPickerModal({ token, booking, onClose, onSaved }: {
  token: string; booking: Booking; onClose: () => void; onSaved: (booking: Booking) => void;
}) {
  const [state, setState] = useState<{ status: "loading" } | { status: "error"; message: string } | { status: "ready"; plans: Plan[] }>({ status: "loading" });
  const [selectedId, setSelectedId] = useState<string | null>(booking.trainingPlanId);
  const [preview, setPreview] = useState<Plan | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listMyPlans(token)
      .then((plans) => setState({ status: "ready", plans }))
      .catch((err: unknown) => setState({ status: "error", message: err instanceof ApiError ? err.message : "Не удалось загрузить планы" }));
  }, [token]);

  useEffect(() => {
    if (!selectedId) { setPreview(null); return; }
    let live = true;
    getPlan(token, selectedId).then((plan) => { if (live) setPreview(plan); }).catch(() => { if (live) setPreview(null); });
    return () => { live = false; };
  }, [token, selectedId]);

  const save = async () => {
    setSaving(true); setError(null);
    try { onSaved(await setBookingPlan(token, booking.id, selectedId)); onClose(); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Не удалось сохранить план"); }
    finally { setSaving(false); }
  };

  return (
    <div className={styles.modalOverlay} onClick={onClose}>
      <div className={`${styles.modalCard} ${styles.planPicker}`} role="dialog" aria-modal="true" aria-label="План занятия" onClick={(e) => e.stopPropagation()}>
        <span className={styles.planPickerKicker}>Подготовка занятия</span>
        <h2 className={styles.planPickerTitle}>План для {booking.athleteFullName}</h2>
        <p className={profileStyles.subtitle}>Выберите план из библиотеки. Спортсмен увидит программу в своей записи и получит уведомление об изменении.</p>
        {state.status === "loading" && <StateScreen kind="loading" title="Загрузка планов…" />}
        {state.status === "error" && <p className={profileStyles.error}>{state.message}</p>}
        {state.status === "ready" && state.plans.length === 0 && <p className={profileStyles.subtitle}>Пока нет планов. Сначала создайте план во вкладке «Библиотека».</p>}
        {state.status === "ready" && state.plans.length > 0 && (
          <div className={styles.planPickerList} role="radiogroup" aria-label="План из библиотеки">
            {state.plans.map((plan) => (
              <button key={plan.id} type="button" role="radio" aria-checked={selectedId === plan.id}
                className={selectedId === plan.id ? `${styles.planPickerOption} ${styles.planPickerSelected}` : styles.planPickerOption}
                onClick={() => setSelectedId(plan.id)}>
                <strong>{plan.name}</strong><span>{plan.sport}{plan.durationMinutes ? ` · ${plan.durationMinutes} мин` : ""}</span>
              </button>
            ))}
          </div>
        )}
        {preview && selectedId === preview.id && (
          <div className={styles.planPickerPreview}>
            <strong>Что увидит спортсмен</strong>
            <p>{preview.description || "План занятия"}</p>
            <span>{preview.exercises.length} упражнений · {preview.exercises.map((item) => item.exerciseName).filter(Boolean).slice(0, 3).join(", ")}{preview.exercises.length > 3 ? "…" : ""}</span>
          </div>
        )}
        {error && <p className={profileStyles.error} role="alert">{error}</p>}
        <div className={profileStyles.formActions}>
          <button type="button" className={profileStyles.buttonPrimary} disabled={saving || selectedId === booking.trainingPlanId} onClick={() => void save()}>{saving ? "Сохраняю…" : "Сохранить план"}</button>
          {booking.trainingPlanId && <button type="button" className={profileStyles.buttonSecondary} disabled={saving} onClick={() => setSelectedId(null)}>Убрать план</button>}
          <button type="button" className={profileStyles.buttonSecondary} disabled={saving} onClick={onClose}>Закрыть</button>
        </div>
      </div>
    </div>
  );
}
