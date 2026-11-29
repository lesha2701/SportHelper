import { Icon, type IconName } from "../shared/Icon";
import styles from "./dashboard.module.css";

interface Action {
  label: string;
  onClick: () => void;
  icon: IconName;
}

export function DashboardActionCard({ title, description, actions }: {
  title: string;
  description: string;
  actions: Action[];
}) {
  return (
    <section className={styles.actionCard} aria-label={title}>
      <div className={styles.actionCardText}>
        <span className={styles.actionCardKicker}>Следующий шаг</span>
        <h2 className={styles.actionCardTitle}>{title}</h2>
        <p className={styles.actionCardDescription}>{description}</p>
      </div>
      <div className={styles.actionCardButtons}>
        {actions.map((action, index) => (
          <button key={action.label} type="button"
            className={index === 0 ? styles.actionCardPrimary : styles.actionCardSecondary}
            onClick={action.onClick}>
            <Icon name={action.icon} size={18} />
            {action.label}
          </button>
        ))}
      </div>
    </section>
  );
}
