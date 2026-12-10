import { useEffect, useRef, useState, type FormEvent } from "react";
import { contestRequest, type ContestMessage } from "../../api/contests";
import styles from "./contests.module.css";
export function ContestMessages({
  path,
  admin = false,
}: {
  path: string;
  admin?: boolean;
}) {
  const [items, setItems] = useState<ContestMessage[]>([]),
    [text, setText] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const pending = useRef(false);
  useEffect(() => {
    let active = true;
    const load = () =>
      contestRequest<ContestMessage[]>(path)
        .then((r) => {
          if (active) {
            setItems(r);
            setError("");
          }
        })
        .catch(() => {
          if (active)
            setError("Не удалось загрузить переписку. Повторим автоматически.");
        });
    void load();
    const timer = setInterval(load, 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [path]);
  async function send(e: FormEvent) {
    e.preventDefault();
    if (pending.current || !text.trim()) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      setItems(
        await contestRequest<ContestMessage[]>(path, "POST", { body: text }),
      );
      setText("");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Не удалось отправить сообщение",
      );
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  return (
    <section className={styles.card}>
      <h2>{admin ? "Переписка с победителем" : "Получение приза"}</h2>
      <p className={styles.muted}>
        Это личная переписка с командой SportArenaGlobal. Другим участникам она
        не видна.
      </p>
      <div className={styles.messages}>
        {[...items].reverse().map((m) => (
          <div
            key={m.id}
            className={`${styles.message} ${m.from_admin ? styles.teamMessage : ""}`}
          >
            <strong>
              {m.from_admin ? "Команда SportArenaGlobal" : "Победитель"}
            </strong>
            <p>{m.body}</p>
            <time>{new Date(m.created_at).toLocaleString("ru-RU")}</time>
          </div>
        ))}
        {!items.length && (
          <p className={styles.muted}>
            Пока нет сообщений. Напишите, чтобы договориться о вручении.
          </p>
        )}
      </div>
      <form onSubmit={send} className={styles.stack}>
        <label>
          Сообщение
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={2000}
            required
            disabled={busy}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button className={styles.primary} disabled={busy || !text.trim()}>
          {busy ? "Отправляем…" : "Отправить сообщение"}
        </button>
      </form>
    </section>
  );
}
