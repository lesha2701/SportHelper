import styles from "./dashboard.module.css";

type Item = { value: string | number; label: string };

export function DashboardStatsCard({ items, onOpen }: { items: Item[]; onOpen?: () => void }) {
  return (
    <section className={`${styles.card} ${styles.span12} ${styles.statsCard}`} aria-label="Статистика">
      <div className={styles.cardHeader}>
        <div>
          <p className={styles.statsKicker}>В цифрах</p>
          <h3 className={styles.cardTitle}>Статистика</h3>
        </div>
        {onOpen && <button type="button" className={styles.statsLink} onClick={onOpen}>Подробнее <span aria-hidden="true">→</span></button>}
      </div>
      <div className={styles.statsGrid}>
        {items.map(({ value, label }) => (
          <div className={styles.statsItem} key={label}>
            <strong>{value}</strong>
            <span>{label}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
