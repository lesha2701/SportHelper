import { Link } from "../Link";
import { PublicShell } from "./PublicShell";
import styles from "./public.module.css";

/** A client navigation to an unknown URL stays a not-found page; HTTP requests
 * receive their real 404 from the public server. */
export function NotFoundPage() {
  return (
    <PublicShell next="/">
      <section className={styles.section}>
        <p className={styles.eyebrow}>Ошибка 404</p>
        <h1 className={styles.sectionTitle}>Эта страница не найдена</h1>
        <p className={styles.sectionIntro}>
          Возможно, адрес изменился или страница больше не доступна.
        </p>
        <div className={styles.ctaRow}>
          <Link to="/" className={styles.cta}>
            На главную
          </Link>
          <Link to="/coaches" className={styles.ctaGhost}>
            Найти тренера
          </Link>
        </div>
      </section>
    </PublicShell>
  );
}
