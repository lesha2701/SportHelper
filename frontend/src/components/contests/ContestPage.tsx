import { count, pluralize } from "../../lib/plural";
import { useEffect, useRef, useState } from "react";
import {
  contestRequest,
  currentContest,
  getContest,
  lastDay,
  contestDate,
  PHASES,
  type Contest,
  type ContestSummary,
} from "../../api/contests";
import { useAuth } from "../../context/AuthContext";
import { loginUrl } from "../../router";
import { Link } from "../Link";
import { PublicShell } from "../public/PublicShell";
import { ContestBanner } from "./ContestBanner";
import { ContestMessages } from "./ContestMessages";
import styles from "./contests.module.css";

const CONTEST_RULES = [
  "Участие добровольное и доступно спортсменам из всех регионов. Нажмите «Участвовать»: подходящие занятия за весь период этого конкурса попадут в рейтинг, даже если вы вступили позже.",
  "Учитываются только оплаченные через платформу занятия с тренером, состоявшиеся в период конкурса. Тренер и спортсмен должны подтвердить проведение. Одноразовый код спортсмена, введённый тренером, также подтверждает занятие с обеих сторон. Автоподтверждение не учитывается.",
  "Самостоятельные, отменённые, неоплаченные занятия, возвраты и спорные тренировки не засчитываются. Запись должна быть создана до начала занятия. Одно занятие — один балл; пересекающиеся по времени занятия спортсмена или тренера не учитываются.",
  "Выше тот, у кого больше засчитанных занятий. При равенстве — больше разных тренировочных дней, затем — раньше достигнут итоговый результат с подтверждениями.",
  "Первый конкурс: 11–31 декабря 2026 года. Далее — с 4-го числа до конца месяца. Время московское. С 1-го по 3-е — перерыв и проверка. Подтверждения принимаются до 00:00 4-го числа; затем администраторы публикуют окончательные итоги.",
  "Команда проверяет подозрительные занятия и может исключить их с указанием причины. Вручную добавить баллы нельзя. До публикации итогов рейтинг предварительный. В публичной таблице видны имя, инициал фамилии и результат; контакты и переписка остаются закрытыми.",
  "Три участника с лучшим результатом получают призы. Если участников с засчитанными занятиями меньше трёх, награждаются только они. Условия получения указаны в карточках призов. Победители договариваются с командой на сайте и подтверждают получение в личном кабинете.",
];
export function ContestPage({
  id,
  embedded = false,
}: {
  id?: string;
  embedded?: boolean;
}) {
  const { state } = useAuth();
  const [contest, setContest] = useState<Contest | null>(null),
    [archive, setArchive] = useState<ContestSummary[]>([]),
    [error, setError] = useState(""),
    [loaded, setLoaded] = useState(false),
    [accepted, setAccepted] = useState(false),
    [busy, setBusy] = useState(false);
  const pending = useRef(false);
  useEffect(() => {
    let active = true;
    setLoaded(false);
    setError("");
    setContest(null);
    setAccepted(false);
    (id ? getContest(id) : currentContest())
      .then((c) => {
        if (active) {
          setContest(c);
          setLoaded(true);
        }
      })
      .catch((e) => {
        if (active) {
          setError(
            e instanceof Error ? e.message : "Не удалось загрузить конкурс",
          );
          setLoaded(true);
        }
      });
    contestRequest<ContestSummary[]>("/api/contests")
      .then((r) => {
        if (active) setArchive(r);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [id]);
  async function action(kind: "join" | "received") {
    if (!contest || pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      setContest(
        await contestRequest<Contest>(
          `/api/contests/${contest.id}/${kind}`,
          "POST",
          kind === "join"
            ? { accepted: true, rules_version: contest.rules_version }
            : undefined,
        ),
      );
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Не удалось выполнить действие",
      );
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  const player =
    state.status === "ready" && state.user.preferredRole === "player";
  const content = (
    <div className={`${styles.page} ${embedded ? styles.embeddedPage : ""}`}>
      <Link to="/" className={styles.back}>
        ← Назад
      </Link>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {!loaded && <p role="status">Загружаем конкурс…</p>}
      {loaded && !contest && !error && (
        <section className={styles.card}>
          <h1>Готовим следующий вызов</h1>
          <p>
            Новые конкурсы начинаются с 4-го числа. Скоро расскажем о призах.
          </p>
        </section>
      )}
      {contest && (
        <>
          <ContestBanner contest={contest} linked={false} />
          <div className={styles.intro}>
            <span className={styles.eyebrow}>{PHASES[contest.phase]}</span>
            <h1>Твой прогресс — твой шанс на приз</h1>
            <p>
              Занимайся с тренером, двигайся к своей цели и следи за
              результатом. Участие по желанию — без отдельной платы за конкурс.
            </p>
          </div>
          <section aria-label="Призы" className={styles.prizes}>
            {contest.prizes.map((p) => (
              <article key={p.place} className={styles.prize}>
                <span className={styles.place}>0{p.place}</span>
                <span className={styles.eyebrow}>{p.place} место</span>
                <h2>{p.title}</h2>
                <p>{p.description}</p>
              </article>
            ))}
          </section>
          <div className={styles.twoColumns}>
            <section className={styles.card}>
              <div className={styles.sectionHead}>
                <h2>Рейтинг спортсменов</h2>
                <span className={styles.tag}>
                  {count(
                    contest.participant_count,
                    "участник",
                    "участника",
                    "участников",
                  )}
                </span>
              </div>
              <p className={styles.muted}>
                {contest.finalized_at
                  ? "Окончательные итоги. Спасибо каждому участнику!"
                  : "Предварительный рейтинг обновляется при открытии страницы после подтверждения занятий."}
              </p>
              {contest.phase === "review" && (
                <p className={styles.notice}>
                  С 1-го по 3-е — проверка и подготовка следующего конкурса.
                  Подтверждения принимаются до{" "}
                  {new Date(contest.review_until).toLocaleString("ru-RU", {
                    timeZone: "Europe/Moscow",
                  })}{" "}
                  МСК. Следующий конкурс начинается 4-го числа.
                </p>
              )}
              <div className={styles.ranking}>
                {contest.leaderboard.map((r) => (
                  <article
                    key={r.place}
                    className={`${styles.rankRow} ${r.is_me ? styles.myRow : ""}`}
                  >
                    <span className={styles.rankPlace}>{r.place}</span>
                    <div>
                      <strong>
                        {r.name}
                        {r.is_me ? " · это ты" : ""}
                      </strong>
                      <small>
                        {count(
                          r.active_days,
                          "тренировочный день",
                          "тренировочных дня",
                          "тренировочных дней",
                        )}
                      </small>
                      {r.award && (
                        <small className={styles.awardState}>
                          {r.award.received_at
                            ? "✓ Получение подтверждено победителем"
                            : r.award.delivered_at
                              ? "Приз передан · ждём подтверждения"
                              : "Готовим вручение"}
                          {r.award.public_note && <> · {r.award.public_note}</>}
                        </small>
                      )}
                    </div>
                    <div className={styles.score}>
                      <strong>{r.training_count}</strong>
                      <small>
                        {pluralize(
                          r.training_count,
                          "занятие",
                          "занятия",
                          "занятий",
                        )}
                      </small>
                    </div>
                  </article>
                ))}
                {!contest.leaderboard.length && (
                  <div className={styles.empty}>
                    <strong>Здесь появятся первые результаты</strong>
                    <p>
                      Подтверждённая оплаченная тренировка с тренером — первый
                      шаг в рейтинге.
                    </p>
                  </div>
                )}
              </div>
              <button
                className={styles.secondary}
                disabled={busy}
                onClick={() => {
                  setBusy(true);
                  getContest(contest.id)
                    .then(setContest)
                    .catch(() => setError("Не удалось обновить рейтинг"))
                    .finally(() => setBusy(false));
                }}
              >
                Обновить рейтинг
              </button>
            </section>
            <aside className={styles.stack}>
              <section className={`${styles.card} ${styles.participation}`}>
                <h2>
                  {contest.my_result
                    ? "Твой результат"
                    : "Присоединяйся к вызову"}
                </h2>
                {contest.my_result ? (
                  <>
                    <strong className={styles.myScore}>
                      {contest.my_result.training_count}
                      <small>
                        {" "}
                        {pluralize(
                          contest.my_result.training_count,
                          "засчитанное занятие",
                          "засчитанных занятия",
                          "засчитанных занятий",
                        )}
                      </small>
                    </strong>
                    <p>
                      {contest.my_result.place
                        ? `Твоё место: ${contest.my_result.place}`
                        : "Место появится после первой засчитанной тренировки."}
                    </p>
                    <p className={styles.muted}>
                      Если занятие не появилось, проверь оплату и подтверждения
                      обеих сторон. Возвраты, споры и пересечения по времени не
                      учитываются.
                    </p>
                  </>
                ) : (
                  <>
                    <p>
                      Если регулярно тренируешься — почему бы не побороться за
                      приз? Вступление добровольное.
                    </p>
                    {state.status !== "ready" ? (
                      <Link
                        className={styles.primary}
                        to={loginUrl(`/contests/${contest.id}`)}
                      >
                        Войти и участвовать
                      </Link>
                    ) : contest.can_join ? (
                      <>
                        <label className={styles.check}>
                          <input
                            type="checkbox"
                            checked={accepted}
                            onChange={(e) => setAccepted(e.target.checked)}
                          />
                          Принимаю правила конкурса и согласен на публикацию
                          имени, инициала фамилии и результата в рейтинге.
                        </label>
                        <button
                          className={styles.primary}
                          disabled={!accepted || busy}
                          onClick={() => void action("join")}
                        >
                          {busy ? "Подключаем…" : "Участвовать"}
                        </button>
                      </>
                    ) : (
                      <p className={styles.notice}>
                        {!player
                          ? "Конкурс для спортсменов. Тренеры помогают им двигаться к цели."
                          : contest.phase === "upcoming"
                            ? "Вступить можно будет в день старта."
                            : "Приём участников этого конкурса завершён."}
                      </p>
                    )}
                  </>
                )}
              </section>
              {contest.my_award && (
                <section className={styles.card}>
                  <h2>Ты в тройке победителей!</h2>
                  <p>
                    {contest.my_award.received_at
                      ? "Спасибо! Получение приза подтверждено."
                      : contest.my_award.delivered_at
                        ? "Команда отметила передачу приза. Подтверди, когда он действительно будет у тебя."
                        : "Напиши команде ниже: договоримся о получении приза."}
                  </p>
                  {contest.my_award.delivered_at &&
                    !contest.my_award.received_at && (
                      <button
                        className={styles.primary}
                        disabled={busy}
                        onClick={() => void action("received")}
                      >
                        Подтверждаю получение приза
                      </button>
                    )}
                </section>
              )}
            </aside>
          </div>
          {contest.my_award && (
            <ContestMessages
              key={contest.id}
              path={`/api/contests/${contest.id}/messages`}
            />
          )}
          <section className={styles.card}>
            <h2>Как всё устроено</h2>
            <ol className={styles.rules}>
              {CONTEST_RULES.map((rule) => (
                <li key={rule}>{rule}</li>
              ))}
            </ol>
            <p className={styles.muted}>
              Период: {contestDate(contest.start_date)} —{" "}
              {contestDate(lastDay(contest.end_date))}. Версия правил:{" "}
              {contest.rules_version}.
            </p>
          </section>
        </>
      )}
      {archive.some((c) => c.id !== contest?.id) && (
        <section className={styles.card}>
          <h2>Все конкурсы</h2>
          <div className={styles.archive}>
            {archive
              .filter((c) => c.id !== contest?.id)
              .map((c) => (
                <Link
                  key={c.id}
                  to={`/contests/${c.id}`}
                  className={styles.archiveItem}
                >
                  <strong>{c.title}</strong>
                  <span>
                    {contestDate(c.start_date)} —{" "}
                    {contestDate(lastDay(c.end_date))}
                  </span>
                  <small>
                    {c.finalized_at
                      ? "Итоги и вручение призов"
                      : "Рейтинг и призы"}{" "}
                    ↗
                  </small>
                </Link>
              ))}
          </div>
        </section>
      )}
    </div>
  );
  return embedded ? content : <PublicShell>{content}</PublicShell>;
}
