import { useEffect, useRef } from "react";
import { Icon } from "./Icon";
import styles from "./StepProgress.module.css";

interface Props {
  steps: readonly string[];
  current: number;
  title: string;
  description?: string;
}

/** A stable step count and a keyboard/screen-reader landing point on each transition. */
export function StepProgress({ steps, current, title, description }: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    heading.current?.scrollIntoView?.({ block: "nearest" });
  }, [current]);
  return (
    <>
    <div className={styles.progress}>
      <p className={styles.counter}>Шаг {current + 1} из {steps.length}</p>
      <ol className={styles.steps} aria-label={`Шаг ${current + 1} из ${steps.length}`}>
        {steps.map((label, index) => (
          <li key={label} className={index === current ? styles.active : index < current ? styles.completed : undefined} aria-current={index === current ? "step" : undefined}>
            <span className={styles.number} aria-hidden="true">{index < current ? <Icon name="check" size={16} /> : index + 1}</span>
            <span>{label}</span>
          </li>
        ))}
      </ol>
    </div>
    <div className={styles.intro}>
      <h2 className={styles.title} ref={heading} tabIndex={-1}>{title}</h2>
      {description && <p className={styles.description}>{description}</p>}
    </div>
    </>
  );
}
