import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { Link } from "../Link";
import { Icon, type IconName } from "../shared/Icon";
import { PublicShell } from "./PublicShell";
import { ProductPreview } from "./ProductPreview";
import publicStyles from "./public.module.css";
import styles from "./forCoaches.module.css";

const BENEFITS: { icon: IconName; title: string; text: string }[] = [
  {
    icon: "users",
    title: "Будьте там, где ищут тренера",
    text: "Расскажите о специализации и опыте. В объявлении спортсмен увидит формат, стоимость и доступное время занятий.",
  },
  {
    icon: "calendar",
    title: "Соберите расписание в одном месте",
    text: "Заявки и подтверждённые записи — в личном кабинете. Подключите уведомления, чтобы узнавать об изменениях и новых обращениях.",
  },
  {
    icon: "book",
    title: "Сохраните свою методику",
    text: "Собирайте библиотеку упражнений, готовьте планы и используйте шаблоны заданий. Меньше повторного ввода — больше внимания спортсмену.",
  },
  {
    icon: "award",
    title: "Делайте прогресс заметным",
    text: "Планы, результаты упражнений и история занятий помогают спортсмену понимать свой путь, а вам — готовить следующие тренировки.",
  },
];
const money = (value: number) =>
  new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency: "RUB",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(value);
const STANDARD_COMMISSION_PERCENT = 20;

/** A local illustration of ordinary paid sessions, never a quote or earnings promise. */
export function CoachIncomeCalculator() {
  const [price, setPrice] = useState("2000");
  const [weekly, setWeekly] = useState("10");
  const [weeks, setWeeks] = useState("4");
  const validNumber = (raw: string, min: number, max: number) =>
    raw.trim() !== "" &&
    Number.isInteger(Number(raw)) &&
    Number(raw) >= min &&
    Number(raw) <= max;
  const valid =
    validNumber(price, 100, 100000) &&
    validNumber(weekly, 0, 70) &&
    validNumber(weeks, 1, 5);
  const count = Number(weekly) * Number(weeks);
  const gross = Number(price) * count;
  const commission = (gross * STANDARD_COMMISSION_PERCENT) / 100;
  return (
    <section
      id="income"
      className={styles.calculator}
      aria-labelledby="income-title"
    >
      <div className={styles.calculatorIntro}>
        <p className={styles.eyebrow}>Ваше расписание. Ваш расчёт.</p>
        <h2 id="income-title">Сколько могут принести ваши занятия?</h2>
        <p>
          Укажите стоимость и комфортную загрузку. Посчитаем сумму после обычной
          комиссии платформы {STANDARD_COMMISSION_PERCENT}%.
        </p>
        <div className={styles.inputs}>
          <label htmlFor="coach-price">
            Стоимость занятия, ₽
            <input
              id="coach-price"
              type="number"
              inputMode="numeric"
              min="100"
              max="100000"
              step="1"
              value={price}
              onChange={(event) => setPrice(event.target.value)}
              aria-describedby="income-limits"
            />
          </label>
          <label htmlFor="coach-weekly">
            Занятий в неделю
            <input
              id="coach-weekly"
              type="number"
              inputMode="numeric"
              min="0"
              max="70"
              step="1"
              value={weekly}
              onChange={(event) => setWeekly(event.target.value)}
              aria-describedby="income-limits"
            />
          </label>
          <label htmlFor="coach-weeks">
            <span id="coach-weeks-label">Рабочих недель в месяце</span>
            <select
              id="coach-weeks"
              aria-labelledby="coach-weeks-label"
              value={weeks}
              onChange={(event) => setWeeks(event.target.value)}
            >
              {[1, 2, 3, 4, 5].map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p id="income-limits" className={styles.small}>
          Стоимость — от 100 до 100 000 ₽, занятий в неделю — от 0 до 70. Только
          целые числа.
        </p>
      </div>
      <div
        className={styles.calculatorResult}
        aria-live="polite"
        aria-atomic="true"
      >
        {valid ? (
          <>
            <p>Вам после комиссии за месяц</p>
            <output
              aria-label="Сумма после комиссии"
              htmlFor="coach-price coach-weekly coach-weeks"
              className={styles.income}
            >
              {money(gross - commission)}
            </output>
            <span className={styles.beforeTax}>
              До ваших налогов и расходов
            </span>
            <dl className={styles.breakdown}>
              <div>
                <dt>Занятий за месяц</dt>
                <dd>{count}</dd>
              </div>
              <div>
                <dt>Общая стоимость занятий</dt>
                <dd>{money(gross)}</dd>
              </div>
              <div>
                <dt>Комиссия платформы · {STANDARD_COMMISSION_PERCENT}%</dt>
                <dd>{money(commission)}</dd>
              </div>
            </dl>
          </>
        ) : (
          <p className={styles.invalid}>
            Заполните поля в указанных пределах — здесь появится расчёт.
          </p>
        )}
        <p className={styles.small}>
          Это пример, а не гарантия заработка. Индивидуальные условия и
          отдельная комиссия за первую тренировку из подбора в расчёт не
          включены. Фактические суммы зависят от проведённых занятий, отмен и
          возвратов.
        </p>
      </div>
    </section>
  );
}

function CoachDesk() {
  return (
    <div
      className={styles.desk}
      aria-label="Пример возможностей кабинета тренера"
    >
      <div className={styles.deskTop}>
        <span>
          <i /> Ваша тренерская
        </span>
        <Icon name="dumbbell" size={22} />
      </div>
      <p className={styles.deskNotice}>Иллюстрация · демонстрационные данные</p>
      <div className={styles.deskProfile}>
        <div className={styles.avatar}>
          <Icon name="user" size={30} />
        </div>
        <div>
          <strong>Ваше имя. Ваша методика.</strong>
          <span>Тренер по индивидуальной подготовке</span>
        </div>
      </div>
      <div className={styles.deskSession}>
        <span className={styles.sessionIcon}>
          <Icon name="calendar" size={22} />
        </span>
        <div>
          <small>Следующее занятие</small>
          <strong>Индивидуальная тренировка</strong>
          <span>18:30 · 60 минут</span>
        </div>
        <Icon name="chevron-right" size={18} />
      </div>
      <div className={styles.deskTools}>
        <span>
          <Icon name="book" size={20} />
          Библиотека
        </span>
        <span>
          <Icon name="clipboard" size={20} />
          План занятия
        </span>
        <span>
          <Icon name="award" size={20} />
          Прогресс
        </span>
      </div>
      <div className={styles.recommendBadge}>
        <Icon name="check-circle" size={22} />
        <div>
          <strong>Меня можно рекомендовать</strong>
          <span>Участие в подборе — по вашему желанию</span>
        </div>
      </div>
    </div>
  );
}

export function ForCoachesPage() {
  const { state } = useAuth();
  const signedIn = state.status === "ready";
  const ctaTo = signedIn ? "/" : "/register?role=coach";
  const ctaText = signedIn ? "Открыть личный кабинет" : "Стать тренером";
  useEffect(() => {
    const previous = document.title;
    document.title =
      "Для тренеров — спортсмены, расписание и развитие практики | SportArenaGlobal";
    return () => {
      document.title = previous;
    };
  }, []);
  return (
    <PublicShell next="/for-coaches">
      <main className={styles.page}>
        <nav className={styles.nav} aria-label="На странице для тренеров">
          <a href="#possibilities">Возможности</a>
          <a href="#matching">Подбор спортсменов</a>
          <a href="#income">Ваш доход</a>
          <a href="#coach-faq">Вопросы</a>
        </nav>
        <section className={styles.hero} aria-labelledby="coach-hero">
          <div className={styles.heroCopy}>
            <p className={styles.eyebrow}>SportArenaGlobal / Для тренеров</p>
            <h1 id="coach-hero">
              Ваш опыт.
              <br />
              <span>Их следующий уровень.</span>
            </h1>
            <p className={styles.lead}>
              Находите спортсменов для платных занятий и развивайте свою
              практику. Записи, планы и результаты — в одном месте.
            </p>
            <div className={styles.actions}>
              <Link to={ctaTo} className={publicStyles.cta}>
                {ctaText}
                <Icon name="chevron-right" size={18} />
              </Link>
              <a href="#possibilities" className={publicStyles.ctaGhost}>
                Что вы получите
              </a>
            </div>
            <p className={styles.heroNote}>
              <Icon name="shield" size={16} />
              Профиль становится доступен после проверки заявки
            </p>
          </div>
          <CoachDesk />
        </section>

        <section
          id="possibilities"
          className={styles.section}
          aria-labelledby="possibilities-title"
        >
          <div className={styles.sectionHeading}>
            <p className={styles.eyebrow}>Больше, чем объявление</p>
            <h2 id="possibilities-title">
              Вы тренируете.
              <br />
              Платформа помогает с остальным.
            </h2>
            <p>
              От первого знакомства со спортсменом до работы над его
              результатом.
            </p>
          </div>
          <div className={styles.benefits}>
            {BENEFITS.map((item) => (
              <article key={item.title}>
                <span className={styles.featureIcon}>
                  <Icon name={item.icon} size={24} />
                </span>
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section
          id="matching"
          className={styles.matching}
          aria-labelledby="matching-title"
        >
          <div>
            <p className={styles.eyebrow}>Помогаем найти друг друга</p>
            <h2 id="matching-title">Мы можем рекомендовать вас спортсменам</h2>
            <p>
              Не каждый спортсмен знает, кого выбрать. Команда помогает с
              подбором и может предложить вашу кандидатуру, если она подходит
              под цель, формат и бюджет человека.
            </p>
            <p>
              После одобрения профиля откройте{" "}
              <strong>«Подбор клиентов»</strong>, ознакомьтесь с условиями и
              включите участие. Вы сами решаете, принимать ли предложение.
            </p>
            <p className={styles.matchTerms}>
              Для первой тренировки со спортсменом, которого привела платформа
              через подбор, действует отдельная разовая комиссия вместо обычной.
              Условия и процент доступны до подключения и в предложении;
              следующие занятия идут по обычным или вашим индивидуальным
              условиям. Подбор не гарантирует количество обращений.
            </p>
          </div>
          <div className={styles.matchSteps}>
            <div className={styles.switchIllustration}>
              <Icon name="check" size={16} />
              <span>Меня можно рекомендовать</span>
              <i aria-hidden="true" />
            </div>
            <ol>
              <li>
                <span>01</span>
                <div>
                  <strong>Включите подбор</strong>
                  <p>Добровольно, после знакомства с условиями.</p>
                </div>
              </li>
              <li>
                <span>02</span>
                <div>
                  <strong>Получите предложение</strong>
                  <p>Посмотрите запрос спортсмена и ответьте.</p>
                </div>
              </li>
              <li>
                <span>03</span>
                <div>
                  <strong>Начните работу вместе</strong>
                  <p>Если спортсмен выберет вас — согласуйте занятие.</p>
                </div>
              </li>
            </ol>
            <p>Можно отключить участие в любой момент.</p>
          </div>
        </section>

        <div className={styles.preview}>
          <ProductPreview initialRole="coach" />
        </div>

        <section className={styles.value} aria-labelledby="value-title">
          <div>
            <p className={styles.eyebrow}>Прозрачные условия</p>
            <h2 id="value-title">За что платформа берёт комиссию?</h2>
            <p>
              За сервис, который помогает организовать работу со спортсменом: от
              видимости в каталоге и записи до планов занятий и прогресса. Мы
              развиваем платформу и помогаем спортсменам находить подходящих
              тренеров.
            </p>
          </div>
          <ul>
            <li>
              <Icon name="users" size={22} />
              <span>
                <strong>Возможность находить спортсменов</strong>Профиль и
                объявления в каталоге, а при включённом подборе — рекомендации
                команды.
              </span>
            </li>
            <li>
              <Icon name="calendar" size={22} />
              <span>
                <strong>Инструменты для работы каждый день</strong>Расписание,
                заявки, уведомления, библиотека и планы занятий.
              </span>
            </li>
            <li>
              <Icon name="wallet" size={22} />
              <span>
                <strong>Платёжная инфраструктура</strong>В комиссию включены
                банковские расходы на приём платежей и перечисление выплат
                тренеру.
              </span>
            </li>
          </ul>
          <div className={styles.commission}>
            <strong>
              {STANDARD_COMMISSION_PERCENT}%<span>обычная комиссия</span>
            </strong>
            <div>
              <h3>Остальная сумма — ваша доля</h3>
              <p>
                При обычных условиях из стоимости оплаченного занятия вам
                остаётся 80% до ваших налогов и расходов. Для подбора и
                индивидуальных договорённостей условия могут отличаться.
              </p>
              <Link to="/coach-offer">
                Посмотреть оферту для тренеров{" "}
                <span aria-hidden="true">↗</span>
              </Link>
            </div>
          </div>
        </section>

        <CoachIncomeCalculator />

        <section className={styles.section} aria-labelledby="start-title">
          <div className={styles.sectionHeading}>
            <p className={styles.eyebrow}>Начать проще, чем кажется</p>
            <h2 id="start-title">Три шага до первого объявления</h2>
          </div>
          <ol className={styles.startSteps}>
            <li>
              <span>01</span>
              <h3>Расскажите о себе</h3>
              <p>
                Короткие шаги регистрации: контакты, опыт, квалификация и
                документы. Понадобятся ИНН и статус самозанятого.
              </p>
            </li>
            <li>
              <span>02</span>
              <h3>Пройдите проверку</h3>
              <p>
                Подтвердите почту кодом. Администраторы проверят заявку;
                документы для проверки останутся приватными.
              </p>
            </li>
            <li>
              <span>03</span>
              <h3>Откройте запись</h3>
              <p>
                Профиль заполнится данными заявки. Добавьте объявление,
                стоимость и доступное время. При желании включите подбор
                клиентов.
              </p>
            </li>
          </ol>
        </section>

        <section
          id="coach-faq"
          className={styles.section}
          aria-labelledby="coach-faq-title"
        >
          <div className={styles.sectionHeading}>
            <p className={styles.eyebrow}>Перед стартом</p>
            <h2 id="coach-faq-title">Частые вопросы</h2>
          </div>
          <div className={publicStyles.faqList}>
            <details className={publicStyles.faqItem}>
              <summary>Вы гарантируете мне новых спортсменов?</summary>
              <p>
                Мы предоставляем каталог и помогаем с подбором. При включённом
                участии команда может рекомендовать вас подходящим спортсменам.
                Количество обращений и заработок не гарантированы: они зависят
                от спроса, специализации, стоимости и доступного времени.
              </p>
            </details>
            <details className={publicStyles.faqItem}>
              <summary>Обязательно ли участвовать в подборе?</summary>
              <p>
                Нет. Вы можете работать через свои объявления. Для рекомендаций
                команды отдельно включите участие в разделе «Подбор клиентов»,
                предварительно прочитав условия. Его можно отключить.
              </p>
            </details>
            <details className={publicStyles.faqItem}>
              <summary>Нужен ли статус самозанятого?</summary>
              <p>
                Да, при регистрации тренера нужно подтвердить статус
                самозанятого и указать ИНН. Администраторы проверят сведения
                вместе с заявкой.
              </p>
            </details>
            <details className={publicStyles.faqItem}>
              <summary>Кто устанавливает стоимость и расписание?</summary>
              <p>
                Вы указываете цену, формат и доступное время в объявлении.
                Спортсмен выбирает подходящее занятие и отправляет заявку на
                запись.
              </p>
            </details>
            <details className={publicStyles.faqItem}>
              <summary>Как устроены оплата и комиссия?</summary>
              <p>
                Обычная комиссия составляет 20%. Для первой тренировки из
                подбора предусмотрены отдельные условия, которые тренер видит
                заранее. Порядок расчётов, отмен и выплат описан в{" "}
                <Link to="/coach-offer">оферте для тренеров</Link>.
              </p>
            </details>
          </div>
        </section>

        <section className={styles.finalCta}>
          <Icon name="dumbbell" size={30} />
          <h2>
            Кому-то нужен
            <br />
            <span>именно ваш опыт.</span>
          </h2>
          <p>
            Расскажите, чему вы можете научить. Мы поможем сделать следующий шаг
            к вашим спортсменам.
          </p>
          <Link to={ctaTo} className={publicStyles.cta}>
            {ctaText}
            <Icon name="chevron-right" size={18} />
          </Link>
        </section>
      </main>
    </PublicShell>
  );
}
