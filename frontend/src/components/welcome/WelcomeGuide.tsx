import { useEffect, useRef, useState } from "react";
import { Icon, type IconName } from "../shared/Icon";
import styles from "./welcome.module.css";

export type WelcomeResult = "completed" | "skipped";
interface WelcomeGuideProps {
  manual?: boolean;
  roles?: { player: boolean; coach: boolean };
  onFinish: (result: WelcomeResult) => void;
}
interface Step { title: string; lead: string; points: string[]; icons: { icon: IconName; label: string }[] }
export const WELCOME_STEP_COUNT = 3;

/** Optional, short help. First-time users get actionable steps in the dashboard instead. */
export function WelcomeGuide({ manual = false, roles, onFinish }: WelcomeGuideProps) {
  const coach = !!roles?.coach && !roles.player;
  const [index, setIndex] = useState(0);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const returnFocus = useRef(document.activeElement);
  const steps: Step[] = coach ? [
    { title: "Ваш старт в SportArenaGlobal", lead: "Меньше времени на организацию — больше на работу со спортсменом.", points: ["Проверьте профиль: данные одобренной анкеты уже перенесены.", "Создайте объявление и укажите доступное время для записей."], icons: [{ icon: "user", label: "Профиль" }, { icon: "clipboard", label: "Объявление" }, { icon: "calendar", label: "Расписание" }] },
    { title: "От заявки до занятия", lead: "Ведите индивидуальные тренировки в одном месте.", points: ["Работайте с входящими заявками и следите за занятиями в календаре.", "Добавляйте план из библиотеки, а после занятия — домашнее задание из шаблона."], icons: [{ icon: "inbox", label: "Заявка" }, { icon: "book", label: "План" }, { icon: "clipboard", label: "Задание" }] },
    { title: "Оставайтесь на связи", lead: "Подключите удобный канал уведомлений в настройках.", points: ["Получайте сообщения о заявках, изменениях записи и напоминания о тренировках. Без рекламы.", "Это знакомство всегда доступно в «Профиль → Помощь» и настройках."], icons: [{ icon: "bell", label: "Напоминания" }, { icon: "calendar", label: "Занятия" }, { icon: "message", label: "Помощь" }] },
  ] : [
    { title: "Ваш старт в SportArenaGlobal", lead: "Тренируйтесь с понятной целью и поддержкой тренера.", points: ["Дополните профиль: имя из регистрации уже подставлено.", "Найдите тренера под свою цель или запланируйте личную тренировку."], icons: [{ icon: "user", label: "Профиль" }, { icon: "search", label: "Тренер" }, { icon: "calendar", label: "Занятие" }] },
    { title: "Ваш план и прогресс", lead: "Всё, что относится к тренировке, — под рукой.", points: ["Смотрите занятия в календаре, открывайте план и выполняйте задания тренера.", "Отмечайте результаты: в статистике можно следить за прогрессом и регулярностью."], icons: [{ icon: "book", label: "План" }, { icon: "clipboard", label: "Задание" }, { icon: "award", label: "Прогресс" }] },
    { title: "Не пропускайте важное", lead: "Подключите удобный канал уведомлений в настройках.", points: ["Получайте изменения записи и напоминания о тренировках. Без рекламных рассылок.", "Это знакомство всегда доступно в «Профиль → Помощь» и настройках."], icons: [{ icon: "bell", label: "Напоминания" }, { icon: "calendar", label: "Занятия" }, { icon: "message", label: "Помощь" }] },
  ];
  const step = steps[index]!;
  const last = index === steps.length - 1;
  useEffect(() => { titleRef.current?.focus(); }, [index]);
  useEffect(() => {
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const keydown = (event: KeyboardEvent) => {
      if (event.key === "ArrowRight") setIndex(value => Math.min(value + 1, WELCOME_STEP_COUNT - 1));
      if (event.key === "ArrowLeft") setIndex(value => Math.max(value - 1, 0));
      if (event.key === "Escape") onFinish(manual ? "completed" : "skipped");
    };
    document.addEventListener("keydown", keydown);
    const panel = document.querySelector<HTMLElement>('[aria-labelledby="welcome-title"]');
    const trap = (event: KeyboardEvent) => {
      if (event.key !== "Tab" || !panel) return;
      const buttons = Array.from(panel.querySelectorAll<HTMLButtonElement>("button:not(:disabled)"));
      const first = buttons[0], end = buttons.at(-1);
      if (event.shiftKey && (document.activeElement === first || document.activeElement === titleRef.current)) { event.preventDefault(); end?.focus(); }
      else if (!event.shiftKey && document.activeElement === end) { event.preventDefault(); first?.focus(); }
    };
    document.addEventListener("keydown", trap);
    const focused = returnFocus.current;
    return () => { document.body.style.overflow = previous; document.removeEventListener("keydown", keydown); document.removeEventListener("keydown", trap); if (focused instanceof HTMLElement && focused.isConnected) focused.focus(); };
  }, [manual, onFinish]);
  return <div className={styles.backdrop}><div className={styles.panel} role="dialog" aria-modal="true" aria-labelledby="welcome-title">
    <div className={styles.topRow}><ol className={styles.dots} aria-label={`Шаг ${index + 1} из ${steps.length}`}>{steps.map((item, i) => <li key={item.title} className={i === index ? `${styles.dot} ${styles.dotActive}` : styles.dot} aria-current={i === index ? "step" : undefined} />)}</ol><button type="button" className={styles.skip} onClick={() => onFinish(manual ? "completed" : "skipped")} aria-label={manual ? "Закрыть" : "Пропустить"}>{manual ? <Icon name="x" size={18} /> : "Пропустить"}</button></div>
    <div className={styles.body}><div className={styles.visual}><div className={styles.bento}>{step.icons.map(item => <div key={item.label} className={styles.tile}><span className={styles.tileIcon}><Icon name={item.icon} size={24} /></span><span className={styles.tileLabel}>{item.label}</span></div>)}</div></div><span className={styles.kicker}>{coach ? "Тренеру" : "Спортсмену"}</span><h1 id="welcome-title" className={styles.title} ref={titleRef} tabIndex={-1}>{step.title}</h1><p className={styles.lead}>{step.lead}</p><ul className={styles.points}>{step.points.map(point => <li key={point}>{point}</li>)}</ul></div>
    <div className={styles.actions}>{index > 0 && <button type="button" className={styles.back} onClick={() => setIndex(value => value - 1)}>Назад</button>}<button type="button" className={styles.primary} onClick={last ? () => onFinish("completed") : () => setIndex(value => value + 1)}>{last ? "Готово" : "Далее"}</button></div>
  </div></div>;
}
