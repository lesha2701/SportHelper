import { useState, type FormEvent } from "react";
import { useAuth } from "../../context/AuthContext";
import { ApiError } from "../../api/client";
import type { CoachProfile, CoachProfileInput } from "../../types/profile";
import { SportSelect } from "../shared/SportSelect";
import styles from "./profile.module.css";
import { TitleWithBack } from "../shared/BackArrow";

interface CoachProfileFormProps {
  initial: CoachProfile | null;
  onSubmit: (input: CoachProfileInput) => Promise<void>;
  onCancel?: () => void;
}

export function CoachProfileForm({ initial, onSubmit, onCancel }: CoachProfileFormProps) {
  const { state: auth } = useAuth();
  const accountName = auth.status === "ready"
    ? [auth.user.firstName, auth.user.lastName].filter(Boolean).join(" ")
    : "";
  const [fullName, setFullName] = useState(initial?.fullName ?? accountName);
  const [sport, setSport] = useState(initial?.sport ?? "");
  const [experienceYears, setExperienceYears] = useState(initial?.experienceYears?.toString() ?? "");
  const [specialization, setSpecialization] = useState(initial?.specialization ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setSaving(true);
    try {
      await onSubmit({
        full_name: fullName.trim(),
        sport: sport.trim(),
        experience_years: experienceYears ? Number(experienceYears) : null,
        specialization: specialization.trim() || null,
        description: description.trim() || null,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось сохранить профиль");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className={styles.screen} onSubmit={handleSubmit}>
      <div className={styles.card}>
        <TitleWithBack onBack={onCancel}>
          <h1 className={styles.pageHeading}>Профиль тренера</h1>
        </TitleWithBack>
        <p className={styles.requiredHint}>Поля со звёздочкой (*) обязательны для заполнения.</p>

        <div className={styles.fieldGrid}>
        <label className={styles.field}>
          <span className={styles.label}>
            Имя<span className={styles.requiredMark}>*</span>
          </span>
          <input
            className={styles.input}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
            maxLength={100}
          />
        </label>
        <SportSelect managed value={sport} onChange={setSport} />
        </div>

        <div className={styles.fieldGrid}>
        <label className={styles.field}>
          <span className={styles.label}>Опыт, лет</span>
          <input
            className={styles.input}
            type="number"
            min={0}
            max={80}
            value={experienceYears}
            onChange={(e) => setExperienceYears(e.target.value)}
          />
        </label>
        <label className={styles.field}>
          <span className={styles.label}>Квалификация / специализация</span>
          <input
            className={styles.input}
            value={specialization}
            onChange={(e) => setSpecialization(e.target.value)}
            maxLength={1000}
          />
        </label>
        </div>

        <label className={styles.field}>
          <span className={styles.label}>Опыт и о себе</span>
          <textarea
            className={styles.textarea}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={4100}
          />
        </label>

        {error && <p className={styles.error}>{error}</p>}

        <div className={styles.formActions}>
          <button type="submit" className={styles.buttonPrimary} disabled={saving}>
            {saving ? "Сохранение…" : "Сохранить"}
          </button>
          {onCancel && (
            <button type="button" className={styles.buttonSecondary} onClick={onCancel} disabled={saving}>
              Отмена
            </button>
          )}
        </div>
      </div>
    </form>
  );
}
