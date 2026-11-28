import { useState } from "react";
import type { Metric, PersonalRecord } from "../../types/metric";
import type { PersonalOverview } from "../../types/stats";
import styles from "./stats.module.css";

function number(value: number): string {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 }).format(value);
}

function duration(minutes: number): string {
  if (!minutes) return "0 мин";
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return hours ? `${hours} ч${rest ? ` ${rest} мин` : ""}` : `${rest} мин`;
}

function dateLabel(value: string): string {
  const [year = 2000, month = 1, day = 1] = value.split("-").map(Number);
  return new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "short" }).format(new Date(year, month - 1, day));
}

function MetricChart({ values }: { values: Metric[] }) {
  const points = [...values].sort((a, b) => a.recordedDate.localeCompare(b.recordedDate)).slice(-12);
  if (points.length < 2) return <p className={styles.note}>Добавьте ещё одно измерение, чтобы увидеть динамику.</p>;
  const numbers = points.map((point) => point.value);
  const min = Math.min(...numbers);
  const max = Math.max(...numbers);
  const range = max - min || 1;
  const coordinates = numbers.map((value, index) => ({
    x: 18 + (index * 564) / (numbers.length - 1),
    y: 112 - ((value - min) / range) * 88,
  }));
  const path = coordinates.map(({ x, y }, index) => `${index ? "L" : "M"}${x},${y}`).join(" ");
  const first = points[0]!;
  const last = points.at(-1)!;
  const change = last.value - first.value;
  const improved = last.higherIsBetter ? change > 0 : change < 0;
  return (
    <>
      <svg className={styles.metricChart} viewBox="0 0 600 138" role="img" aria-label={`Динамика ${last.name}: от ${number(first.value)} до ${number(last.value)}`}>
        <line x1="18" y1="112" x2="582" y2="112" stroke="var(--color-border)" />
        <path d={path} fill="none" stroke="var(--color-primary)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        {coordinates.map(({ x, y }, index) => <circle key={`${points[index]!.id}-${index}`} cx={x} cy={y} r="5" fill="var(--color-primary)" />)}
      </svg>
      <div className={styles.chartFooter}>
        <span>{dateLabel(first.recordedDate)} · {number(first.value)} {first.unit}</span>
        <strong>{change === 0 ? "Без изменений" : `${improved ? "↗" : "↘"} ${change > 0 ? "+" : ""}${number(change)} ${last.unit ?? ""}`}</strong>
        <span>{dateLabel(last.recordedDate)} · {number(last.value)} {last.unit}</span>
      </div>
    </>
  );
}

export function ProgressSection({ metrics, records, onAdd }: { metrics: Metric[]; records: PersonalRecord[]; onAdd: () => void }) {
  const [selected, setSelected] = useState("");
  const groups = new Map<string, Metric[]>();
  for (const metric of metrics) {
    const key = `${metric.name}\u0000${metric.unit ?? ""}`;
    groups.set(key, [...(groups.get(key) ?? []), metric]);
  }
  const activeKey = groups.has(selected) ? selected : (groups.keys().next().value ?? "");
  const active = groups.get(activeKey) ?? [];
  const latest = [...active].sort((a, b) => b.recordedDate.localeCompare(a.recordedDate))[0];
  const record = records.find((item) => item.name === latest?.name && item.unit === latest?.unit);
  return (
    <section className={styles.section} aria-labelledby="progress-title">
      <div className={styles.sectionHeading}>
        <div><span className={styles.eyebrow}>01 / РЕЗУЛЬТАТ</span><h2 id="progress-title">Ваш прогресс</h2></div>
        <button type="button" className={styles.action} onClick={onAdd}>+ Добавить показатель</button>
      </div>
      <div className={styles.progressGrid}>
        <div className={styles.card}>
          {groups.size ? (
            <>
              <label className={styles.selectorLabel} htmlFor="metric-select">Показатель</label>
              <select id="metric-select" className={styles.selector} value={activeKey} onChange={(event) => setSelected(event.target.value)}>
                {[...groups.keys()].map((key) => <option key={key} value={key}>{key.replace("\u0000", " · ")}</option>)}
              </select>
              <div className={styles.metricSummary}>
                <strong>{number(latest!.value)} <small>{latest!.unit}</small></strong>
                <span>Последнее измерение · {dateLabel(latest!.recordedDate)}</span>
              </div>
              <MetricChart values={active} />
            </>
          ) : <div className={styles.empty}><strong>Начните отслеживать результат</strong><p>Запишите первый показатель: вес, скорость, дистанцию или любой свой результат.</p></div>}
        </div>
        <div className={`${styles.card} ${styles.recordCard}`}>
          <span className={styles.cardKicker}>Личный рекорд</span>
          {record ? <><strong className={styles.recordValue}>{number(record.value)} <small>{record.unit}</small></strong><span>{record.name}</span><p className={styles.note}>Зафиксирован {dateLabel(record.recordedDate)}</p></> : <p className={styles.note}>Рекорд появится после первого измерения.</p>}
          {records.length > 1 && <div className={styles.moreRecords}>{records.filter((item) => item !== record).slice(0, 3).map((item) => <div key={`${item.name}-${item.unit}`}><span>{item.name}</span><strong>{number(item.value)} {item.unit}</strong></div>)}</div>}
        </div>
      </div>
    </section>
  );
}

export function ContentSection({ overview }: { overview: PersonalOverview }) {
  const workout = overview.workout;
  return (
    <section className={styles.section} aria-labelledby="content-title">
      <div className={styles.sectionHeading}><div><span className={styles.eyebrow}>02 / СОДЕРЖАНИЕ</span><h2 id="content-title">Что вы тренировали</h2></div></div>
      <div className={styles.card}>
        {workout.sessions ? <>
          <p className={styles.note}>По {workout.sessions} завершённым записям упражнений</p>
          <div className={styles.numbers}>
            <div><strong>{number(workout.exercises)}</strong><span>Упражнений</span></div>
            <div><strong>{number(workout.sets)}</strong><span>Подходов</span></div>
            <div><strong>{number(workout.reps)}</strong><span>Повторений</span></div>
            {workout.volumeKg > 0 && <div><strong>{number(workout.volumeKg)} кг</strong><span>Объём нагрузки</span></div>}
            {workout.seconds > 0 && <div><strong>{duration(Math.round(workout.seconds / 60))}</strong><span>Упражнения на время</span></div>}
            {workout.meters > 0 && <div><strong>{number(workout.meters)} м</strong><span>Дистанция</span></div>}
          </div>
          {workout.topExercises.length > 0 && <div className={styles.exerciseList}><h3>Чаще всего</h3>{workout.topExercises.map((item) => <div key={item.name}><span>{item.name}</span><strong>{item.sessions} {item.sessions === 1 ? "занятие" : "занятий"}</strong></div>)}</div>}
        </> : <div className={styles.empty}><strong>Здесь появится содержание занятий</strong><p>Завершите тренировку и отметьте выполненные подходы — мы соберём упражнения, повторения и нагрузку.</p></div>}
      </div>
    </section>
  );
}

export function RhythmSection({ overview }: { overview: PersonalOverview }) {
  const maxSessions = Math.max(1, ...overview.weekly.map((week) => week.sessions));
  const difference = overview.thisMonthCount - overview.previousMonthCount;
  return (
    <section className={styles.section} aria-labelledby="rhythm-title">
      <div className={styles.sectionHeading}><div><span className={styles.eyebrow}>03 / РЕГУЛЯРНОСТЬ</span><h2 id="rhythm-title">Тренировочный ритм</h2></div></div>
      <div className={styles.rhythmGrid}>
        <div className={styles.card}>
          <span className={styles.cardKicker}>Всё время</span>
          <strong className={styles.heroNumber}>{duration(overview.totalMinutes)}</strong>
          <p className={styles.note}>По длительности проведённых личных тренировок в календаре</p>
          <div className={styles.numbers}>
            <div><strong>{overview.completedCount}</strong><span>Тренировок</span></div>
            <div><strong>{duration(overview.averageDurationMinutes)}</strong><span>В среднем занятие</span></div>
            <div><strong>{number(overview.averagePerWeek)}</strong><span>В среднем за неделю</span></div>
            <div><strong>{overview.activeDaysThisMonth}</strong><span>Дней с тренировкой в этом месяце</span></div>
          </div>
        </div>
        <div className={styles.card}>
          <span className={styles.cardKicker}>Месяц к месяцу</span>
          <div className={styles.monthCompare}><div><strong>{overview.previousMonthCount}</strong><span>Прошлый месяц</span></div><span className={styles.monthArrow}>→</span><div><strong>{overview.thisMonthCount}</strong><span>Этот месяц</span></div></div>
          <p className={styles.monthMessage}>{overview.thisMonthCount === 0 ? "Начните с одной тренировки в этом месяце." : difference > 0 ? `На ${difference} больше, чем в прошлом месяце. Продолжайте!` : difference === 0 ? "Вы держите темп прошлого месяца." : `Пока на ${-difference} меньше. Впереди ещё есть время!`}</p>
          <div className={styles.streak}><span aria-hidden="true">🔥</span><strong>{overview.weeklyStreak}</strong><span>{overview.weeklyStreak === 1 ? "неделя подряд" : "недель подряд"}</span></div>
          <p className={styles.note}>Серия сохраняется, если была хотя бы одна тренировка каждую неделю. Текущая неделя ещё не прерывает её.</p>
        </div>
        <div className={`${styles.card} ${styles.weekCard}`}>
          <div className={styles.weekHead}><h3>По неделям</h3><span>Последние 8 недель</span></div>
          <div className={styles.weekChart} role="img" aria-label={`Тренировки за последние восемь недель: ${overview.weekly.map((week) => week.sessions).join(", ")}`}>
            {overview.weekly.map((week) => <div className={styles.weekColumn} key={week.weekStart}><span>{week.sessions || ""}</span><div className={styles.weekTrack}><div style={{ height: `${week.sessions ? Math.max(10, week.sessions / maxSessions * 100) : 0}%` }} /></div><small>{dateLabel(week.weekStart)}</small></div>)}
          </div>
        </div>
      </div>
    </section>
  );
}
