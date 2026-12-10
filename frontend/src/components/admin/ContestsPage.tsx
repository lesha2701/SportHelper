import { useState, type FormEvent } from "react";
import {
  contestRequest,
  contestDate,
  lastDay,
  PHASES,
  type Contest,
  type ContestSummary,
  type Prize,
} from "../../api/contests";
import { useAdminQuery, PageHead, errorText } from "./adminUi";
import { useStepUp } from "./stepUp";
import { ContestBanner } from "../contests/ContestBanner";
import { ContestMessages } from "../contests/ContestMessages";
import { Link } from "../Link";
import { useLocation } from "../../router";
import styles from "../contests/contests.module.css";

interface BookingRow {
  id: string;
  athlete_user_id: string;
  coach_user_id: string;
  starts_at: string;
  duration_minutes: number;
  payment_status: string | null;
  confirmation_state: string | null;
  coach_marked_at: string | null;
  confirmed_method: string | null;
  exclusion_reason: string | null;
  counted: boolean;
}
const emptyPrizes = (): Prize[] =>
  [1, 2, 3].map((place) => ({ place, title: "", description: "" }));
function followingMonth() {
  const d = new Date();
  return new Date(Date.UTC(d.getFullYear(), d.getMonth() + 1, 1))
    .toISOString()
    .slice(0, 7);
}
export function ContestsPage() {
  const { search } = useLocation();
  const { query, reload } = useAdminQuery(
    () => contestRequest<ContestSummary[]>("/api/admin/contests"),
    [],
  );
  const [selected, setSelected] = useState<string | null>(
      new URLSearchParams(search).get("contest"),
    ),
    [creating, setCreating] = useState(false);
  return (
    <>
      <PageHead
        title="Конкурсы"
        hint="Текущий конкурс, подготовка следующего месяца и вручение призов."
      />
      <div className={styles.stack}>
        <p className={styles.notice}>
          С 1-го по 3-е число — проверка и подготовка, с 4-го — новый конкурс.
          Подготовьте и опубликуйте следующий месяц заранее: после старта призы
          и оформление фиксируются.
        </p>
        <div className={styles.adminTabs}>
          <button
            className={styles.primary}
            onClick={() => {
              setCreating(true);
              setSelected(null);
            }}
          >
            Подготовить следующий конкурс
          </button>
          {query.status === "ready" &&
            query.data.map((c) => (
              <button
                key={c.id}
                className={`${styles.secondary} ${selected === c.id ? styles.activeTab : ""}`}
                onClick={() => {
                  setSelected(c.id);
                  setCreating(false);
                }}
              >
                {c.title} · {c.published ? "Опубликован" : "Черновик"}
              </button>
            ))}
        </div>
        {query.status === "error" && <p role="alert">{query.message}</p>}
        {creating ? (
          <ContestEditor
            onSaved={(id) => {
              setSelected(id);
              setCreating(false);
              reload();
            }}
          />
        ) : query.status === "ready" && (selected ?? query.data[0]?.id) ? (
          <ContestControl
            key={selected ?? query.data[0]!.id}
            id={selected ?? query.data[0]!.id}
            onChanged={reload}
          />
        ) : (
          <p>Загружаем конкурсы…</p>
        )}
      </div>
    </>
  );
}
function ContestEditor({
  contest,
  onSaved,
}: {
  contest?: Contest;
  onSaved: (id: string) => void;
}) {
  const [month, setMonth] = useState(
      contest?.month.slice(0, 7) ?? followingMonth(),
    ),
    [title, setTitle] = useState(contest?.title ?? ""),
    [theme, setTheme] = useState<Contest["theme"]>(contest?.theme ?? "energy"),
    [banner, setBanner] = useState(contest?.banner_url ?? ""),
    [prizes, setPrizes] = useState<Prize[]>(contest?.prizes ?? emptyPrizes()),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function save(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const c = await contestRequest<Contest>("/api/admin/contests", "POST", {
        month: month + "-01",
        title,
        theme,
        banner_url: banner.trim() || null,
        prizes,
      });
      onSaved(c.id);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className={`${styles.card} ${styles.stack}`} onSubmit={save}>
      <h2>{contest ? "Оформление и призы" : "Следующий конкурс"}</h2>
      <p className={styles.muted}>
        Сохранение относится только к выбранному месяцу. Для запуска также
        нажмите «Опубликовать». Отдельное изображение необязательно: встроенные
        баннеры уже готовы.
      </p>
      <fieldset
        disabled={busy}
        className={styles.stack}
        style={{ border: 0, padding: 0, margin: 0 }}
      >
        <label>
          Месяц
          <input
            type="month"
            required
            value={month}
            onChange={(e) => setMonth(e.target.value)}
            disabled={!!contest}
          />
        </label>
        <label>
          Название
          <input
            required
            maxLength={120}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        <label>
          Стиль баннера
          <select
            value={theme}
            onChange={(e) => setTheme(e.target.value as Contest["theme"])}
          >
            <option value="winter">Новогодний · ёлка и подарки</option>
            <option value="energy">Спортивный · красный акцент</option>
            <option value="classic">Классический · тёмный</option>
          </select>
        </label>
        <label>
          Своё изображение баннера — HTTPS-ссылка (необязательно)
          <input
            type="url"
            maxLength={1000}
            value={banner}
            placeholder="https://…"
            onChange={(e) => setBanner(e.target.value)}
          />
        </label>
        <div className={styles.prizes}>
          {prizes.map((p, i) => (
            <div className={`${styles.card} ${styles.stack}`} key={p.place}>
              <h3>{p.place} место</h3>
              <label>
                Приз
                <input
                  required
                  maxLength={160}
                  value={p.title}
                  onChange={(e) =>
                    setPrizes(
                      prizes.map((x, j) =>
                        j === i ? { ...x, title: e.target.value } : x,
                      ),
                    )
                  }
                />
              </label>
              <label>
                Условия получения, формат, регион
                <textarea
                  required
                  maxLength={2000}
                  value={p.description}
                  onChange={(e) =>
                    setPrizes(
                      prizes.map((x, j) =>
                        j === i ? { ...x, description: e.target.value } : x,
                      ),
                    )
                  }
                />
              </label>
            </div>
          ))}
        </div>
      </fieldset>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      <button className={styles.primary} disabled={busy}>
        {busy ? "Сохраняем…" : `Сохранить для ${month}`}
      </button>
    </form>
  );
}
function ContestControl({
  id,
  onChanged,
}: {
  id: string;
  onChanged: () => void;
}) {
  const { query, reload } = useAdminQuery(
    () => contestRequest<Contest>(`/api/admin/contests/${id}`),
    [id],
  );
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [saved, setSaved] = useState(""),
    [winner, setWinner] = useState<string | null>(null),
    [finalizeChecked, setFinalizeChecked] = useState(false);
  const { run } = useStepUp();
  async function action(kind: string) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await run(() =>
        contestRequest(`/api/admin/contests/${id}/${kind}`, "POST"),
      );
      setSaved(
        kind === "publish"
          ? "Конкурс опубликован. Он начнётся автоматически в указанную дату."
          : "Итоги зафиксированы, победителям отправлены уведомления.",
      );
      reload();
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  if (query.status !== "ready")
    return (
      <p>{query.status === "error" ? query.message : "Загружаем конкурс…"}</p>
    );
  const c = query.data;
  return (
    <div className={styles.stack}>
      <ContestBanner contest={c} />
      <div className={styles.card}>
        <h2>{PHASES[c.phase]}</h2>
        <p>
          {contestDate(c.start_date)} — {contestDate(lastDay(c.end_date))} ·{" "}
          {c.participant_count} участников
        </p>
        <p className={styles.muted}>
          Проверка до{" "}
          {new Date(c.review_until).toLocaleString("ru-RU", {
            timeZone: "Europe/Moscow",
          })}{" "}
          МСК. Следующий конкурс начинается 4-го числа.
        </p>
        {saved && (
          <p className={styles.notice} role="status">
            {saved}
          </p>
        )}
        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        <Link className={styles.secondary} to={`/contests/${id}`}>
          Открыть публичную страницу
        </Link>
        {!c.published && (
          <button
            className={styles.primary}
            disabled={busy}
            onClick={() => void action("publish")}
          >
            Опубликовать конкурс
          </button>
        )}
        {c.can_finalize && (
          <div>
            <label className={styles.check}>
              <input
                type="checkbox"
                checked={finalizeChecked}
                onChange={(e) => setFinalizeChecked(e.target.checked)}
              />
              Я проверил засчитанные занятия и исключения. Итоговый рейтинг
              будет зафиксирован, победители получат уведомления.
            </label>
            <button
              className={styles.primary}
              disabled={busy || !finalizeChecked}
              onClick={() => void action("finalize")}
            >
              Зафиксировать итоги и уведомить победителей
            </button>
          </div>
        )}
      </div>
      {(c.phase === "draft" || c.phase === "upcoming") && (
        <ContestEditor
          contest={c}
          onSaved={() => {
            setSaved(
              `Изменения сохранены для ${c.month.slice(0, 7)}. Другие конкурсы не изменены.`,
            );
            reload();
            onChanged();
          }}
        />
      )}
      <section className={styles.card}>
        <h2>Рейтинг и вручение призов</h2>
        {!c.leaderboard.length && (
          <p className={styles.muted}>Пока нет засчитанных занятий.</p>
        )}
        {c.leaderboard.map((r) => (
          <div className={styles.rankRow} key={r.user_id}>
            <span className={styles.rankPlace}>{r.place}</span>
            <div>
              <strong>{r.name}</strong>
              <small>
                {r.training_count} занятий · {r.active_days} дней
              </small>
              {r.award && (
                <small>
                  {r.award.received_at
                    ? "Получение подтверждено"
                    : r.award.delivered_at
                      ? "Передан · ждём подтверждения"
                      : "Готовим вручение"}
                </small>
              )}
            </div>
            {r.award && (
              <button
                className={styles.secondary}
                onClick={() => setWinner(r.user_id!)}
              >
                Переписка и приз
              </button>
            )}
          </div>
        ))}
      </section>
      {winner && (
        <div className={styles.stack}>
          <WinnerControl
            key={winner}
            id={id}
            userId={winner}
            award={c.leaderboard.find((r) => r.user_id === winner)!.award!}
            onChanged={reload}
          />
          <ContestMessages
            key={`${id}:${winner}`}
            path={`/api/admin/contests/${id}/winners/${winner}/messages`}
            admin
          />
        </div>
      )}
      <ContestBookings
        id={id}
        finalized={!!c.finalized_at}
        onChanged={reload}
      />
    </div>
  );
}
function WinnerControl({
  id,
  userId,
  award,
  onChanged,
}: {
  id: string;
  userId: string;
  award: NonNullable<Contest["my_award"]>;
  onChanged: () => void;
}) {
  const [note, setNote] = useState(award.public_note),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [checked, setChecked] = useState(false);
  async function deliver(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    try {
      await contestRequest(
        `/api/admin/contests/${id}/winners/${userId}/delivered`,
        "POST",
        { public_note: note },
      );
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className={`${styles.card} ${styles.stack}`} onSubmit={deliver}>
      <h2>Передача приза</h2>
      <label>
        Публичная заметка (без телефона, адреса и других личных данных)
        <textarea
          value={note}
          maxLength={1000}
          onChange={(e) => setNote(e.target.value)}
          disabled={!!award.received_at}
        />
      </label>
      {!award.received_at ? (
        <>
          <label className={styles.check}>
            <input
              type="checkbox"
              checked={checked}
              onChange={(e) => setChecked(e.target.checked)}
            />
            Приз действительно передан победителю. Подтверждение победитель
            отметит сам.
          </label>
          <button className={styles.primary} disabled={busy || !checked}>
            Отметить передачу приза
          </button>
        </>
      ) : (
        <p>✓ Победитель подтвердил получение</p>
      )}
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
function ContestBookings({
  id,
  finalized,
  onChanged,
}: {
  id: string;
  finalized: boolean;
  onChanged: () => void;
}) {
  const { query, reload } = useAdminQuery(
    () => contestRequest<BookingRow[]>(`/api/admin/contests/${id}/bookings`),
    [id],
  );
  const [reason, setReason] = useState(""),
    [chosen, setChosen] = useState<BookingRow | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function decide(e: FormEvent) {
    e.preventDefault();
    if (!chosen || busy) return;
    setBusy(true);
    try {
      await contestRequest(
        `/api/admin/contests/${id}/exclude/${chosen.id}`,
        chosen.exclusion_reason ? "DELETE" : "POST",
        { reason },
      );
      setChosen(null);
      setReason("");
      reload();
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className={styles.card}>
      <h2>Проверка занятий</h2>
      <p className={styles.muted}>
        До 1000 последних записей участников за период. Баллы нельзя добавить
        вручную. Исключения и восстановления записываются в журнал
        администратора.
      </p>
      {query.status === "ready" ? (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Тренировка</th>
                <th>Оплата и подтверждение</th>
                <th>Зачёт</th>
                <th>Действие</th>
              </tr>
            </thead>
            <tbody>
              {query.data.map((b) => (
                <tr key={b.id}>
                  <td>
                    <Link to="/admin/trainings">
                      {new Date(b.starts_at).toLocaleString("ru-RU", {
                        timeZone: "UTC",
                      })}
                    </Link>
                    <small>{b.duration_minutes} мин.</small>
                    <small>Игрок: {b.athlete_user_id}</small>
                    <small>Тренер: {b.coach_user_id}</small>
                  </td>
                  <td>
                    {b.payment_status ?? "Нет оплаты"}
                    <small>
                      {b.confirmation_state ?? "Нет подтверждения"} ·{" "}
                      {b.confirmed_method ?? "—"}
                    </small>
                    <small>
                      {b.coach_marked_at
                        ? "Тренер отметил проведение"
                        : "Нет отметки тренера"}
                    </small>
                  </td>
                  <td>
                    {b.counted
                      ? "✓ Засчитана"
                      : b.exclusion_reason
                        ? "Исключена"
                        : "Не соответствует правилам"}
                    {b.exclusion_reason && <small>{b.exclusion_reason}</small>}
                  </td>
                  <td>
                    {!finalized && (
                      <button
                        className={styles.secondary}
                        onClick={() => {
                          setChosen(b);
                          setReason("");
                          setError("");
                        }}
                      >
                        {b.exclusion_reason ? "Восстановить" : "Исключить"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>{query.status === "error" ? query.message : "Загружаем записи…"}</p>
      )}
      {chosen && (
        <form className={styles.stack} onSubmit={decide}>
          <h3>
            {chosen.exclusion_reason ? "Восстановить" : "Исключить"} занятие
          </h3>
          <label>
            Обязательная причина
            <textarea
              required
              minLength={5}
              maxLength={1000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button
            className={styles.primary}
            disabled={busy || reason.trim().length < 5}
          >
            Подтвердить решение
          </button>
          <button
            type="button"
            className={styles.secondary}
            onClick={() => setChosen(null)}
          >
            Отмена
          </button>
        </form>
      )}
    </section>
  );
}
