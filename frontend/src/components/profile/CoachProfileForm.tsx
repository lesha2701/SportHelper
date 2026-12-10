import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import type { CoachProfile, CoachProfileInput } from "../../types/profile";
import { SportSelect } from "../shared/SportSelect";
import { StepProgress } from "../shared/StepProgress";
import wizard from "../shared/StepProgress.module.css";
import { TitleWithBack } from "../shared/BackArrow";
import { numberIssue, useProfileSteps } from "./useProfileSteps";
import styles from "./profile.module.css";

interface Props {
  initial: CoachProfile | null;
  onSubmit: (input: CoachProfileInput) => Promise<void>;
  onCancel?: () => void;
}
const STEPS = ["Основное", "Опыт", "Описание"];
const FIELDS = { full_name: 0, sport: 0, experience_years: 1, specialization: 1, description: 2 };

export function CoachProfileForm({ initial, onSubmit, onCancel }: Props) {
  const { state: auth } = useAuth();
  const accountName = auth.status === "ready" ? [auth.user.firstName, auth.user.lastName].filter(Boolean).join(" ") : "";
  const [fullName, setFullName] = useState(initial?.fullName ?? accountName);
  const [sport, setSport] = useState(initial?.sport ?? "");
  const [experienceYears, setExperienceYears] = useState(initial?.experienceYears?.toString() ?? "");
  const [specialization, setSpecialization] = useState(initial?.specialization ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const flow = useProfileSteps(index => {
    if (index === 0) {
      if (!fullName.trim()) return { field: "full_name", message: "Укажите имя." };
      if (fullName.trim().length > 100) return { field: "full_name", message: "Имя должно быть не длиннее 100 символов." };
      if (!sport.trim()) return { field: "sport", message: "Выберите вид спорта." };
    }
    if (index === 1) return numberIssue(experienceYears, "experience_years", "Опыт", 0, 80, true);
    return null;
  }, FIELDS, () => onSubmit({
    full_name: fullName.trim(), sport: sport.trim(),
    experience_years: experienceYears ? Number(experienceYears) : null,
    specialization: specialization.trim() || null, description: description.trim() || null,
  }));
  const titles = ["Основные данные", "Опыт и специализация", "Расскажите о себе"];
  const descriptions = [initial ? "Данные вашей карточки уже заполнены. Проверьте имя и вид спорта." : "Имя из регистрации уже подставлено. Выберите вид спорта.", "Проверьте перенесённую квалификацию или дополните её. Эти поля можно заполнить позже.", "Описание поможет спортсменам познакомиться с вашим подходом. Документы для проверки здесь не публикуются."];
  return <form ref={flow.form} className={styles.screen} onSubmit={flow.submit} onChange={flow.clearIssue} noValidate>
    <div className={styles.card}>
      <TitleWithBack onBack={flow.saving ? undefined : flow.step > 0 ? flow.back : onCancel}><h1 className={styles.pageHeading}>Профиль тренера</h1></TitleWithBack>
      <StepProgress steps={STEPS} current={flow.step} title={titles[flow.step]!} description={descriptions[flow.step]} />
      {flow.issue && <p className={styles.error} role="alert">{flow.issue.message}</p>}
      <fieldset className={styles.wizardFields} disabled={flow.saving}>
        {flow.step === 0 && <div className={styles.fieldGrid}>
          <label className={styles.field}><span className={styles.label}>Имя<span className={styles.requiredMark}>*</span></span><input name="full_name" className={styles.input} value={fullName} onChange={event => setFullName(event.target.value)} required maxLength={100} aria-invalid={flow.issue?.field === "full_name"} /></label>
          <SportSelect managed name="sport" value={sport} onChange={setSport} />
        </div>}
        {flow.step === 1 && <div className={styles.fieldGrid}>
          <label className={styles.field}><span className={styles.label}>Опыт, лет</span><input name="experience_years" className={styles.input} type="number" min={0} max={80} step={1} value={experienceYears} onChange={event => setExperienceYears(event.target.value)} aria-invalid={flow.issue?.field === "experience_years"} /></label>
          <label className={styles.field}><span className={styles.label}>Квалификация / специализация</span><input name="specialization" className={styles.input} value={specialization} onChange={event => setSpecialization(event.target.value)} maxLength={1000} /></label>
        </div>}
        {flow.step === 2 && <label className={styles.field}><span className={styles.label}>Опыт и о себе</span><textarea name="description" className={styles.textarea} value={description} onChange={event => setDescription(event.target.value)} maxLength={4100} /></label>}
      </fieldset>
      <div className={wizard.actions}>
        {flow.step > 0 && <button type="button" className={styles.buttonSecondary} disabled={flow.saving} onClick={flow.back}>Назад</button>}
        <button type="submit" className={styles.buttonPrimary} disabled={flow.saving}>{flow.saving ? "Сохранение…" : flow.step === 2 ? "Сохранить" : `Далее: ${STEPS[flow.step + 1]!.toLowerCase()}`}</button>
      </div>
      {onCancel && <button type="button" className={styles.wizardCancel} disabled={flow.saving} onClick={onCancel}>Отмена</button>}
    </div>
  </form>;
}
