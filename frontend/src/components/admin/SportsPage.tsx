import { useEffect, useState, type FormEvent } from "react";
import { listAdminSports, saveAdminSports, type SportOption } from "../../api/sports";
import { errorText, PageHead } from "./adminUi";
import styles from "./admin.module.css";

export function SportsPage() {
  const [options, setOptions] = useState<SportOption[] | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  function load() {
    setError("");
    void listAdminSports().then(setOptions).catch((err: unknown) => setError(errorText(err)));
  }

  useEffect(load, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!options || saving) return;
    setSaving(true);
    setError("");
    setSaved(false);
    try {
      setOptions(await saveAdminSports(options.filter((sport) => sport.enabled).map((sport) => sport.name)));
      setSaved(true);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHead title="Виды спорта" />
      <p>Отметьте виды спорта, которые будут доступны при регистрации.</p>
      {error && <p role="alert">{error}</p>}
      {saved && <p role="status">Список сохранён.</p>}
      {options ? (
        <form onSubmit={submit}>
          <button className={styles.button} disabled={saving || !options.some((sport) => sport.enabled)}>Сохранить</button>
          <fieldset className={styles.sportsGrid} disabled={saving}>
            <legend>Показывать при регистрации</legend>
            {options.map((sport) => (
              <label key={sport.name}>
                <input type="checkbox" checked={sport.enabled} onChange={(event) => {
                  const enabled = event.target.checked;
                  setSaved(false);
                  setOptions(options.map((item) => item.name === sport.name ? { ...item, enabled } : item));
                }} /> {sport.name}
              </label>
            ))}
          </fieldset>
        </form>
      ) : error ? <button className={styles.button} onClick={load}>Повторить</button> : <p role="status">Загрузка…</p>}
    </>
  );
}
