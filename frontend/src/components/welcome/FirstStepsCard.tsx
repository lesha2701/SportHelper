import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { getCalendar } from "../../api/calendar";
import { listMyListings } from "../../api/coachListings";
import { completeOnboarding } from "../../api/users";
import { isOnboardingDue } from "../../types/user";
import { Icon, type IconName } from "../shared/Icon";
import styles from "./firstSteps.module.css";

interface Props {
  token: string;
  role: "coach" | "player";
  hasProfile: boolean;
  onOpenProfile: () => void;
  onOpenSettings: () => void;
  onMarketplaceAction: () => void;
  onCreateTraining: () => void;
}

/** First-use guidance lives in the dashboard and never intercepts a booking or notification link. */
export function FirstStepsCard({ token, role, hasProfile, onOpenProfile, onOpenSettings, onMarketplaceAction, onCreateTraining }: Props) {
  const { state, updateUser } = useAuth();
  const user = state.status === "ready" ? state.user : null;
  const due = !!user && isOnboardingDue(user);
  const [collapsed, setCollapsed] = useState(false);
  const [activityDone, setActivityDone] = useState<boolean | null>(null);
  const [activityError, setActivityError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!due) return;
    let active = true;
    setActivityDone(null);
    setActivityError(false);
    const today = new Date();
    const from = new Date(today.getFullYear(), today.getMonth(), 1);
    const to = new Date(today.getFullYear(), today.getMonth() + 2, 0);
    const iso = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
    const load = role === "coach"
      ? listMyListings(token).then(items => items.length > 0)
      : getCalendar(token, iso(from), iso(to)).then(items => items.some(item => item.type === "training" && item.status !== "cancelled"));
    void load.then(done => { if (active) setActivityDone(done); })
      .catch(() => { if (active) setActivityError(true); });
    return () => { active = false; };
  }, [due, role, token, attempt]);

  if (!due || !user) return null;
  const notificationsDone = user.telegramLinked || user.vkLinked;
  const completed = Number(hasProfile) + Number(activityDone === true) + Number(notificationsDone);
  const steps: { title: string; text: string; icon: IconName; done: boolean; action: string; onClick: () => void }[] = [
    { title: role === "coach" ? "Проверьте профиль" : "Дополните профиль", text: role === "coach" ? "Данные анкеты уже перенесены. Добавьте то, что поможет спортсмену выбрать вас." : "Имя уже заполнено. Укажите вид спорта и цели занятий.", icon: "user", done: hasProfile, action: "Открыть профиль", onClick: onOpenProfile },
    { title: role === "coach" ? "Создайте объявление" : "Запланируйте занятие", text: role === "coach" ? "Укажите формат, стоимость и свободное время для записей." : "Найдите тренера под свою цель или начните с личной тренировки.", icon: role === "coach" ? "clipboard" : "calendar", done: activityDone === true, action: role === "coach" ? "Создать объявление" : "Найти тренера", onClick: onMarketplaceAction },
    { title: "Подключите уведомления", text: "Заявки, изменения записи и напоминания о тренировках. Без рекламных рассылок.", icon: "bell", done: notificationsDone, action: "Настроить уведомления", onClick: onOpenSettings },
  ];
  const finish = async () => {
    setSaving(true); setError(false);
    try { updateUser(await completeOnboarding(token)); }
    catch { setError(true); }
    finally { setSaving(false); }
  };
  return (
    <section className={styles.card} aria-labelledby="first-steps-title">
      <div className={styles.header}>
        <div><p className={styles.eyebrow}>Ваш старт · {completed} из 3</p><h2 id="first-steps-title">{role === "coach" ? "Всё готово для ваших первых записей" : "Начните с занятия для себя"}</h2></div>
        <button type="button" className={styles.textButton} aria-expanded={!collapsed} aria-controls="first-steps-body" onClick={() => setCollapsed(value => !value)}>{collapsed ? "Развернуть" : "Свернуть"}</button>
      </div>
      <progress className={styles.progress} value={completed} max={3} aria-label="Выполненные первые шаги" />
      {!collapsed && <div id="first-steps-body">
        <ol className={styles.steps}>{steps.map((step, index) => <li key={step.title} className={styles.step}>
          <span className={`${styles.number} ${step.done ? styles.done : ""}`} aria-label={step.done ? "Выполнено" : `Шаг ${index + 1}`}>{step.done ? <Icon name="check" size={19} /> : index + 1}</span>
          <h3>{step.title}</h3><p>{step.text}</p>
          <button type="button" className={styles.action} onClick={step.done && index === 1 ? onMarketplaceAction : step.onClick}>{step.done && index === 1 ? (role === "coach" ? "Создать ещё объявление" : "Найти тренера") : step.action}<Icon name="chevron-right" size={15} /></button>
          {index === 1 && role === "player" && !step.done && <button type="button" className={styles.textButton} onClick={onCreateTraining}>Создать личную тренировку</button>}
        </li>)}</ol>
        {activityError && <p className={styles.hint}>Не удалось проверить {role === "coach" ? "объявления" : "занятия"}. <button type="button" className={styles.textButton} onClick={() => setAttempt(value => value + 1)}>Повторить</button></p>}
        {error && <p role="alert" className={styles.hint}>Не удалось сохранить. Попробуйте ещё раз.</p>}
        <div className={styles.footer}><span>Можно вернуться к подсказкам в разделе «Помощь».</span><button type="button" className={styles.textButton} disabled={saving} onClick={() => void finish()}>{saving ? "Сохраняем…" : completed === 3 ? "Завершить знакомство" : "Больше не показывать"}</button></div>
      </div>}
    </section>
  );
}
