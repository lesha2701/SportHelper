import { useEffect, useState } from "react";
import { listSports } from "../../api/sports";
import { COMMON_SPORTS } from "../../types/profile";
import styles from "../profile/profile.module.css";

interface SportSelectProps {
  name?: string;
  value: string;
  onChange: (sport: string) => void;
  label?: string;
  required?: boolean;
  /** Without it the empty choice is allowed (a filter-like use). */
  placeholder?: string;
  disabled?: boolean;
  managed?: boolean;
}

/** The sport picker used by every form. A value that is not in the list (an older record) stays selectable. */
export function SportSelect({ name, value, onChange, label = "Вид спорта", required = true, placeholder = "Выберите вид спорта", disabled, managed = false }: SportSelectProps) {
  const [enabled, setEnabled] = useState<string[]>([]);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!managed) return;
    let active = true;
    void listSports().then((items) => { if (active) setEnabled(items); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [managed]);
  const options = managed ? enabled : COMMON_SPORTS;
  const legacy = value && !options.includes(value) ? value : null;
  return (
    <div className={styles.field}>
      <label className={styles.field}>
      <span className={styles.label}>
        {label}
        {required && <span className={styles.requiredMark}>*</span>}
      </span>
      <select name={name} className={styles.select} value={value} onChange={(e) => onChange(e.target.value)} required={required} disabled={disabled}>
        <option value="">{placeholder}</option>
        {legacy && <option value={legacy}>{legacy}</option>}
        {options.map((sport) => (
          <option key={sport} value={sport}>
            {sport}
          </option>
        ))}
      </select>
      </label>
      {managed && failed && <span role="alert">Не удалось загрузить виды спорта. Обновите страницу.</span>}
    </div>
  );
}
