import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { SKILL_LEVEL_LABELS, type PlayerProfile, type PlayerProfileInput, type SkillLevel } from "../../types/profile";
import { SportSelect } from "../shared/SportSelect";
import { StepProgress } from "../shared/StepProgress";
import wizard from "../shared/StepProgress.module.css";
import { TitleWithBack } from "../shared/BackArrow";
import { numberIssue, useProfileSteps } from "./useProfileSteps";
import styles from "./profile.module.css";

interface Props {
  initial: PlayerProfile | null;
  onSubmit: (input: PlayerProfileInput) => Promise<void>;
  onCancel?: () => void;
}
const STEPS = ["Ваш спорт", "О вас", "Цели"];
const FIELDS = { full_name: 0, sport: 0, position: 0, level: 0, age: 1, height_cm: 1, weight_kg: 1, goals: 2, load_restrictions: 2 };

export function PlayerProfileForm({ initial, onSubmit, onCancel }: Props) {
  const { state: auth } = useAuth();
  const accountName = auth.status === "ready" ? [auth.user.firstName, auth.user.lastName].filter(Boolean).join(" ") : "";
  const [fullName, setFullName] = useState(initial?.fullName ?? accountName);
  const [age, setAge] = useState(initial?.age?.toString() ?? "");
  const [heightCm, setHeightCm] = useState(initial?.heightCm?.toString() ?? "");
  const [weightKg, setWeightKg] = useState(initial?.weightKg?.toString() ?? "");
  const [sport, setSport] = useState(initial?.sport ?? "");
  const [position, setPosition] = useState(initial?.position ?? "");
  const [level, setLevel] = useState<SkillLevel | "">(initial?.level ?? "");
  const [goals, setGoals] = useState(initial?.goals ?? "");
  const [loadRestrictions, setLoadRestrictions] = useState(initial?.loadRestrictions ?? "");
  const flow = useProfileSteps(index => {
    if (index === 0) {
      if (!fullName.trim()) return { field: "full_name", message: "Укажите имя." };
      if (fullName.trim().length > 100) return { field: "full_name", message: "Имя должно быть не длиннее 100 символов." };
      if (!sport.trim()) return { field: "sport", message: "Выберите вид спорта." };
    }
    if (index === 1) return numberIssue(age, "age", "Возраст", 3, 100, true)
      ?? numberIssue(heightCm, "height_cm", "Рост", 50, 260, true)
      ?? numberIssue(weightKg, "weight_kg", "Вес", 15, 300);
    return null;
  }, FIELDS, () => onSubmit({
    full_name: fullName.trim(), sport: sport.trim(), age: age ? Number(age) : null,
    height_cm: heightCm ? Number(heightCm) : null, weight_kg: weightKg ? Number(weightKg) : null,
    position: position.trim() || null, level: level || null,
    goals: goals.trim() || null, load_restrictions: loadRestrictions.trim() || null,
  }));
  const titles = ["Ваш спорт", "Немного о вас", "Ваши цели"];
  const descriptions = ["Имя из регистрации уже подставлено. Выберите вид спорта, остальное — по желанию.", "Возраст, рост и вес необязательны. Можно просто перейти дальше и добавить их позже.", "Расскажите, к чему стремитесь. Цели и ограничения тоже можно заполнить позже."];
  return <form ref={flow.form} className={styles.screen} onSubmit={flow.submit} onChange={flow.clearIssue} noValidate>
    <div className={styles.card}>
      <TitleWithBack onBack={flow.saving ? undefined : flow.step > 0 ? flow.back : onCancel}><h1 className={styles.pageHeading}>Профиль игрока</h1></TitleWithBack>
      <StepProgress steps={STEPS} current={flow.step} title={titles[flow.step]!} description={descriptions[flow.step]} />
      {flow.issue && <p className={styles.error} role="alert">{flow.issue.message}</p>}
      <fieldset className={styles.wizardFields} disabled={flow.saving}>
        {flow.step === 0 && <>
          <div className={styles.fieldGrid}>
            <label className={styles.field}><span className={styles.label}>Имя<span className={styles.requiredMark}>*</span></span><input name="full_name" className={styles.input} value={fullName} onChange={event => setFullName(event.target.value)} required maxLength={100} aria-invalid={flow.issue?.field === "full_name"} /></label>
            <SportSelect managed name="sport" value={sport} onChange={setSport} />
          </div>
          <div className={styles.fieldGrid}>
            <label className={styles.field}><span className={styles.label}>Уровень</span><select name="level" className={styles.select} value={level} onChange={event => setLevel(event.target.value as SkillLevel | "")}><option value="">Не указан</option>{Object.entries(SKILL_LEVEL_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            <label className={styles.field}><span className={styles.label}>Игровая позиция</span><input name="position" className={styles.input} value={position} onChange={event => setPosition(event.target.value)} maxLength={50} /></label>
          </div>
        </>}
        {flow.step === 1 && <div className={styles.fieldGrid}>
          <label className={styles.field}><span className={styles.label}>Возраст</span><input name="age" className={styles.input} type="number" min={3} max={100} step={1} value={age} onChange={event => setAge(event.target.value)} aria-invalid={flow.issue?.field === "age"} /></label>
          <label className={styles.field}><span className={styles.label}>Рост, см</span><input name="height_cm" className={styles.input} type="number" min={50} max={260} step={1} value={heightCm} onChange={event => setHeightCm(event.target.value)} aria-invalid={flow.issue?.field === "height_cm"} /></label>
          <label className={styles.field}><span className={styles.label}>Вес, кг</span><input name="weight_kg" className={styles.input} type="number" min={15} max={300} step="0.1" value={weightKg} onChange={event => setWeightKg(event.target.value)} aria-invalid={flow.issue?.field === "weight_kg"} /></label>
        </div>}
        {flow.step === 2 && <div className={styles.fieldGrid}>
          <label className={styles.field}><span className={styles.label}>Цели</span><textarea name="goals" className={styles.textarea} value={goals} onChange={event => setGoals(event.target.value)} maxLength={1000} /></label>
          <label className={styles.field}><span className={styles.label}>Ограничения по нагрузке</span><textarea name="load_restrictions" className={styles.textarea} value={loadRestrictions} onChange={event => setLoadRestrictions(event.target.value)} maxLength={1000} /></label>
        </div>}
      </fieldset>
      <div className={wizard.actions}>
        {flow.step > 0 && <button type="button" className={styles.buttonSecondary} disabled={flow.saving} onClick={flow.back}>Назад</button>}
        <button type="submit" className={styles.buttonPrimary} disabled={flow.saving}>{flow.saving ? "Сохранение…" : flow.step === 2 ? "Сохранить" : `Далее: ${STEPS[flow.step + 1]!.toLowerCase()}`}</button>
      </div>
      {onCancel && <button type="button" className={styles.wizardCancel} disabled={flow.saving} onClick={onCancel}>Отмена</button>}
    </div>
  </form>;
}
