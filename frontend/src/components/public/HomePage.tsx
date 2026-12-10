import { CurrentContestBanner } from "../contests/ContestBanner";
import { useEffect, useState } from "react";
import { ProductPreview } from "./ProductPreview";
import { ProBadge } from "../shared/ProBadge";
import { listListings } from "../../api/coachListings";
import { Link } from "../Link";
import { Icon } from "../shared/Icon";
import type { CoachListingCard } from "../../types/coachListing";
import { PublicShell } from "./PublicShell";
import styles from "./public.module.css";

const STEPS = [
  { title: "Найдите тренера", text: "Каталог открыт для всех: смотрите профили, отзывы, цены и свободное время — без регистрации." },
  { title: "Запишитесь на занятие", text: "Выберите удобный слот. Тренер подтвердит запись, и она появится в вашем календаре." },
  { title: "Тренируйтесь и растите", text: "Итоги занятий и статистика помогают видеть прогресс от тренировки к тренировке." },
];

const PLAYER_POINTS = ["Личный календарь тренировок", "Записи к тренерам и отзывы после занятий", "Метрики и разбор прогресса"];
const COACH_POINTS = ["Объявления и расписание с доступными слотами", "Записи на индивидуальные занятия", "Планы тренировок и библиотека упражнений"];

function PreviewCard({ listing }: { listing: CoachListingCard }) {
  return (
    <Link to={`/coaches?listing=${listing.id}`} className={styles.previewCard}>
      <span className={styles.previewSport}>{listing.sport}</span>
      <h3 className={styles.previewTitle}>{listing.title}</h3>
      <p className={styles.previewMeta}>
        {listing.coachFullName}
        {listing.coachIsPro && <ProBadge />}
        {listing.location ? ` · ${listing.location}` : ""}
        {listing.averageRating !== null ? ` · ★ ${listing.averageRating.toFixed(1)}` : ""}
      </p>
      <span className={styles.previewPrice}>
        {listing.pricePerSession !== null ? `${listing.pricePerSession} ${listing.currency}` : "Цена по запросу"}
      </span>
    </Link>
  );
}

/** The landing page a signed-out visitor sees at "/". */
export function HomePage() {
  const [listings, setListings] = useState<CoachListingCard[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    listListings("", {})
      .then((items) => !cancelled && setListings(items.slice(0, 3)))
      .catch(() => !cancelled && setListings([]));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <PublicShell>
      <div style={{ margin: "16px 16px 24px" }}><CurrentContestBanner /></div>
      <section className={styles.ambassador} aria-labelledby="hero-title">
        <div className={styles.ambassadorContent}>
          <span className={styles.ambassadorEyebrow}>Амбассадор SportArenaGlobal</span>
          <blockquote className={styles.ambassadorQuote}>
            <h1 id="hero-title">
              <span className={styles.quoteStart}>Хватит ждать —</span> тренируйся <span className={styles.ambassadorAccent}>у лучших</span>
            </h1>
            <footer>
              <strong>Сергей Карасёв</strong>
              <span>Игрок ПБК «Зенит»</span>
            </footer>
          </blockquote>
          <p className={styles.heroBenefit}>Найдите тренера под свою цель. Планируйте занятия и замечайте свой прогресс — от первой тренировки к следующей.</p>
          <div className={styles.ctaRow}>
            <Link to="/coaches" className={styles.cta}>
              Найти тренера
            </Link>
            <Link to="/register" className={styles.ctaGhost}>
              Создать аккаунт
            </Link>
          </div>
        </div>
        <img
          className={styles.ambassadorPhoto}
          src="/sergey-karasev.jpg"
          alt="Сергей Карасёв"
          width="1122"
          height="1402"
          loading="eager"
        />
      </section>
      <div className={styles.trustStrip} aria-label="Что важно знать">
        <span><Icon name="shield" size={17} />Проверяем заявки новых тренеров</span>
        <span><Icon name="eye" size={17} />Каталог открыт без регистрации</span>
        <span><Icon name="bell" size={17} />Уведомления о занятиях без рекламы</span>
      </div>
      <ProductPreview />
      <section className={styles.section} aria-labelledby="how-title">
        <div className={styles.sectionHead}>
          <h2 id="how-title" className={styles.sectionTitle}>
            Как это работает
          </h2>
        </div>
        <ol className={styles.steps}>
          {STEPS.map((step) => (
            <li key={step.title} className={styles.step}>
              <h3 className={styles.stepTitle}>{step.title}</h3>
              <p className={styles.stepText}>{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      {listings && listings.length > 0 && (
        <section className={styles.section} aria-labelledby="coaches-title">
          <div className={styles.sectionHead}>
            <h2 id="coaches-title" className={styles.sectionTitle}>
              Тренеры на платформе
            </h2>
            <Link to="/coaches" className={styles.sectionLink}>
              Весь каталог →
            </Link>
          </div>
          <div className={styles.previewGrid}>
            {listings.map((listing) => (
              <PreviewCard key={listing.id} listing={listing} />
            ))}
          </div>
        </section>
      )}

      <section className={styles.section} aria-labelledby="roles-title">
        <div className={styles.sectionHead}>
          <h2 id="roles-title" className={styles.sectionTitle}>
            Для кого
          </h2>
        </div>
        <div className={styles.roles}>
          <div className={styles.roleCard}>
            <h3 className={styles.stepTitle}>Игрокам</h3>
            <ul className={styles.roleList}>
              {PLAYER_POINTS.map((point) => (
                <li key={point}>
                  <Icon name="check" size={16} />
                  {point}
                </li>
              ))}
            </ul>
            <Link to="/coaches" className={styles.sectionLink}>Найти своего тренера →</Link>
          </div>
          <div className={`${styles.roleCard} ${styles.roleCardDark}`}>
            <h3 className={styles.stepTitle}>Тренерам</h3>
            <ul className={styles.roleList}>
              {COACH_POINTS.map((point) => (
                <li key={point}>
                  <Icon name="check" size={16} />
                  {point}
                </li>
              ))}
            </ul>
            <Link to="/register?role=coach" className={styles.sectionLink}>Стать тренером на платформе →</Link>
          </div>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="about-title">
        <div className={styles.aboutCard}>
          <div><p className={styles.eyebrow}>О платформе</p><h2 id="about-title" className={styles.sectionTitle}>Ближе к своей спортивной цели</h2><p>SportArenaGlobal объединяет спортсменов и тренеров для индивидуальных занятий. Мы создаём место, где проще найти специалиста, договориться о тренировке и продолжить работу над результатом.</p><p>Информация об операторе и правилах сервиса — в <Link to="/terms">пользовательском соглашении</Link>.</p></div>
          <ul className={styles.aboutPoints}><li><Icon name="shield" size={20} /><span>Заявки новых тренеров рассматривают администраторы. Документы для проверки остаются приватными.</span></li><li><Icon name="calendar" size={20} /><span>Записи, планы занятий и задания собраны в одном месте.</span></li><li><Icon name="award" size={20} /><span>Статистика помогает замечать регулярность и изменения результатов.</span></li></ul>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="faq-title">
        <div className={styles.sectionHead}><div><p className={styles.eyebrow}>Перед первым занятием</p><h2 id="faq-title" className={styles.sectionTitle}>Частые вопросы</h2></div></div>
        <div className={styles.faqList}>
          <details className={styles.faqItem}><summary>Как вы проверяете тренеров?</summary><p>При регистрации тренер заполняет анкету и прикладывает документы о квалификации. Администраторы рассматривают заявку, могут запросить дополнения и принимают решение о допуске к работе. Проверочные документы не публикуются в профиле.</p></details>
          <details className={styles.faqItem}><summary>Нужно ли регистрироваться, чтобы выбрать тренера?</summary><p>Нет. Каталог, объявления и профили можно посмотреть заранее. Аккаунт понадобится, когда вы решите записаться на занятие.</p></details>
          <details className={styles.faqItem}><summary>Как записаться на тренировку?</summary><p>Откройте объявление тренера, выберите доступное время и отправьте заявку. Статус записи и дальнейшие действия будут доступны в личном кабинете.</p></details>
          <details className={styles.faqItem}><summary>Где посмотреть стоимость и условия оплаты?</summary><p>Стоимость указана в объявлении тренера, условия конкретного занятия — при оформлении записи. Подробные правила оплаты описаны в <Link to="/service-terms">условиях тренировочных услуг</Link>.</p></details>
          <details className={styles.faqItem}><summary>Что делать, если тренировку нужно отменить или перенести?</summary><p>Откройте запись в личном кабинете. Возможность отмены, переноса и условия возврата зависят от обстоятельств и времени до занятия. Ознакомьтесь с <Link to="/service-terms">правилами отмены и переноса</Link> перед бронированием.</p></details>
          <details className={styles.faqItem}><summary>Можно ли тренироваться самостоятельно?</summary><p>Да. Создавайте личные тренировки, добавляйте упражнения и отслеживайте свои результаты. Записываться к тренеру для этого не обязательно.</p></details>
          <details className={styles.faqItem}><summary>Зачем подключать уведомления?</summary><p>Чтобы получать сообщения о заявках, изменениях записи и напоминания о занятиях. Подключение добровольное, доступные каналы находятся в настройках аккаунта. Рекламных рассылок не будет.</p></details>
        </div>
      </section>
      <section className={styles.bottomCta}>
        <h2>Следующий шаг к вашей цели — первое занятие</h2>
        <Link to="/register" className={styles.cta}>
          Начать тренироваться
        </Link>
      </section>
    </PublicShell>
  );
}
