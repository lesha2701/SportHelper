import { useState } from "react";
import { Icon } from "../shared/Icon";
import styles from "./public.module.css";

const VIEWS = ["Календарь", "План и задания", "Прогресс"] as const;

/** An interactive illustration: no account, real user data, bookings or writes. */
export function ProductPreview({ initialRole = "player" }: { initialRole?: "player" | "coach" }) {
  const [role, setRole] = useState<"player" | "coach">(initialRole);
  const [view, setView] = useState<(typeof VIEWS)[number]>("Календарь");
  const [day, setDay] = useState(1);
  const [done, setDone] = useState(false);
  return <section className={styles.section} aria-labelledby="product-title">
    <div className={styles.sectionHead}><div><p className={styles.eyebrow}>Загляните внутрь</p><h2 id="product-title" className={styles.sectionTitle}>От первого занятия до прогресса</h2></div><p className={styles.sectionIntro}>Попробуйте переключить разделы — регистрация не нужна.</p></div>
    <div className={styles.productDemo}>
      <div className={styles.demoHeader}><div className={styles.demoRole} aria-label="Для кого показать пример"><button type="button" aria-pressed={role === "player"} onClick={() => setRole("player")}>Я спортсмен</button><button type="button" aria-pressed={role === "coach"} onClick={() => setRole("coach")}>Я тренер</button></div><span className={styles.demoNotice}>Пример интерфейса · демонстрационные данные</span></div>
      <div className={styles.demoTabs} role="group" aria-label="Раздел примера">{VIEWS.map(label => <button key={label} type="button" aria-pressed={view === label} onClick={() => setView(label)}>{label}</button>)}</div>
      <div className={styles.demoLayout}>
        <div className={styles.demoExplanation}><span className={styles.demoIcon}><Icon name={view === "Календарь" ? "calendar" : view === "Прогресс" ? "award" : "book"} size={28} /></span><h3>{view === "Календарь" ? (role === "player" ? "Ваше время для себя" : "Занятия под контролем") : view === "План и задания" ? (role === "player" ? "Понятно, что делать дальше" : "Подготовка без лишней рутины") : (role === "player" ? "Замечайте свои достижения" : "Видно, как растёт спортсмен")}</h3><p>{view === "Календарь" ? "Ближайшее занятие, время и место — в одном календаре. Выберите день в примере." : view === "План и задания" ? (role === "coach" ? "Соберите план из библиотеки и назначьте домашнее задание из шаблона после занятия." : "Откройте план занятия, выполните домашнюю работу и отправьте отчёт тренеру.") : "Результаты упражнений, регулярность и время тренировок помогают увидеть движение к цели."}</p></div>
        <div className={styles.demoCanvas} aria-live="polite">
          {view === "Календарь" && <><div className={styles.demoCardHeading}><h4>Эта неделя</h4><span>Пример расписания</span></div><div className={styles.demoDays}>{["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((label, index) => <button type="button" key={label} aria-label={`Показать пример на ${label}`} aria-pressed={day === index} onClick={() => setDay(index)}><span>{label}</span><strong>{12 + index}</strong>{[1, 3, 5].includes(index) && <i aria-hidden="true" />}</button>)}</div>{[1, 3, 5].includes(day) ? <div className={styles.demoSession}><span className={styles.demoTime}>{day === 5 ? "11:00" : "18:30"}<small>60 минут</small></span><div><h4>{day === 3 ? "Работа над броском" : "Индивидуальная тренировка"}</h4><p>{role === "coach" ? "Спортсмен: Алексей · Баскетбол" : "С тренером · Баскетбол"}</p><span className={styles.demoBadge}>Запись подтверждена</span></div></div> : <div className={styles.demoRest}><Icon name="sun" size={28} /><h4>День для восстановления</h4><p>В этом примере на выбранный день нет занятий.</p></div>}</>}
          {view === "План и задания" && <><div className={styles.demoCardHeading}><h4>План занятия</h4><span>Баскетбол · 60 минут</span></div><ol className={styles.demoExercises}>{[["Разминка", "10 мин · суставная гимнастика"], ["Техника броска", "3 подхода по 10 бросков"], ["Заминка", "5 мин · восстановление"]].map(([title, detail], i) => <li key={title}><span>{String(i + 1).padStart(2, "0")}</span><div><strong>{title}</strong><small>{detail}</small></div></li>)}</ol><div className={styles.demoHomework}><div><span className={styles.eyebrow}>Домашнее задание</span><h4>Потренировать ведение мяча</h4><p>3 подхода по 2 минуты. Добавьте комментарий для тренера.</p></div><button type="button" aria-pressed={done} onClick={() => setDone(value => !value)}><Icon name={done ? "check-circle" : "clipboard"} size={16} />{done ? "Отчёт отправлен · пример" : "Попробовать отправить отчёт"}</button></div></>}
          {view === "Прогресс" && <><div className={styles.demoCardHeading}><h4>Ваш прогресс</h4><span>Пример за 4 недели</span></div><div className={styles.demoMetrics}><div><strong>8</strong><span>тренировок</span></div><div><strong>6 ч</strong><span>на занятия</span></div><div><strong>4</strong><span>недели подряд</span></div></div><div className={styles.demoChart} role="img" aria-label="Демонстрационный результат: точных бросков из десяти — 4, 5, 6 и 7 за четыре недели"><span>Точные броски из 10</span><div>{[4, 5, 6, 7].map((value, i) => <div key={i}><strong>{value}/10</strong><i style={{ height: `${value * 12}px` }} /><small>Нед. {i + 1}</small></div>)}</div></div></>}
        </div>
      </div>
    </div>
  </section>;
}
