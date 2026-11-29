import type { Plan } from "../../types/plan";
import { PLAN_SECTIONS, PLAN_SECTION_LABELS } from "../../types/plan";
import profileStyles from "../profile/profile.module.css";
import styles from "./sessionLearning.module.css";

export function SessionPlanCard({ plan, coachName }: { plan: Plan; coachName?: string }) {
  return (
    <section className={`${profileStyles.card} ${styles.planCard}`} aria-label="План занятия">
      <div className={styles.sectionTop}>
        <div><span className={styles.kicker}>{coachName ? `Подготовил тренер ${coachName}` : "Программа занятия"}</span><h2 className={styles.heading}>План: {plan.name}</h2></div>
        <span className={styles.status}>{plan.exercises.length} упражнений{plan.durationMinutes ? ` · ${plan.durationMinutes} мин` : ""}</span>
      </div>
      {plan.description && <p className={styles.planDescription}>{plan.description}</p>}
      {PLAN_SECTIONS.map((section) => {
        const exercises = plan.exercises.filter((item) => item.section === section);
        if (!exercises.length) return null;
        return (
          <div className={styles.planSection} key={section}>
            <h3>{PLAN_SECTION_LABELS[section]}</h3>
            {exercises.map((item, index) => (
              <div className={styles.planExercise} key={item.id}>
                <span>{String(index + 1).padStart(2, "0")}</span>
                <div><strong>{item.exerciseName ?? "Упражнение удалено"}</strong>
                  <small>{[item.sets !== null && `${item.sets} подхода`, item.reps !== null && `${item.reps} повторений`, item.durationSeconds !== null && `${item.durationSeconds} сек`, item.restSeconds !== null && `отдых ${item.restSeconds} сек`, item.notes].filter(Boolean).join(" · ")}</small>
                </div>
              </div>
            ))}
          </div>
        );
      })}
      {plan.comment && <p className={styles.planDescription}>{plan.comment}</p>}
    </section>
  );
}
