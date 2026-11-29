import styles from "./profile.module.css";

/** Long, human-written text in a detail card. Fact rows are reserved for short values. */
export function DetailProse({ title, children }: { title: string; children: string }) {
  return (
    <section className={styles.proseSection}>
      <h2 className={styles.proseHeading}>{title}</h2>
      <p className={styles.proseText}>{children}</p>
    </section>
  );
}
