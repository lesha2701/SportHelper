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
const STEPS = ["Основное", "Опыт и цели", "Занятия"];
const FIELDS = { full_name: 0, sport: 0, experience_years: 1, specialization: 1, description: 2, target_audience: 1, training_goals: 1, training_locations: 2, first_session: 2 };

export function CoachProfileForm({ initial, onSubmit, onCancel }: Props) {
  const { state: auth } = useAuth();
  const accountName = auth.status === "ready" ? [auth.user.firstName, auth.user.lastName].filter(Boolean).join(" ") : "";
  const [fullName, setFullName] = useState(initial?.fullName ?? accountName);
  const [sport, setSport] = useState(initial?.sport ?? "");
  const [experienceYears, setExperienceYears] = useState(initial?.experienceYears?.toString() ?? "");
  const [specialization, setSpecialization] = useState(initial?.specialization ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [targetAudience, setTargetAudience] = useState(initial?.targetAudience ?? "");
  const [trainingGoals, setTrainingGoals] = useState(initial?.trainingGoals ?? "");
  const [trainingLocations, setTrainingLocations] = useState(initial?.trainingLocations ?? "");
  const [firstSession, setFirstSession] = useState(initial?.firstSession ?? "");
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
    target_audience: targetAudience.trim() || null, training_goals: trainingGoals.trim() || null,
    training_locations: trainingLocations.trim() || null, first_session: firstSession.trim() || null,
    specialization: specialization.trim() || null, description: description.trim() || null,
  }));
  const titles = ["Основные данные", "Опыт и цели спортсменов", "Как проходят занятия"];
  const descriptions = [initial ? "Данные вашей карточки уже заполнены. Проверьте имя и вид спорта." : "Имя из регистрации уже подставлено. Выберите вид спорта.", "Помогите спортсмену понять, подойдут ли ему ваши занятия. Все дополнительные поля необязательны.", "Эта информация появится в публичном профиле. Укажите район или зал без личного адреса. Документы для проверки остаются закрытыми."];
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
          <label className={styles.field}><span className={styles.label}>Кому подойдут занятия</span><textarea name="target_audience" className={styles.textarea} rows={3} value={targetAudience} onChange={event => setTargetAudience(event.target.value)} maxLength={800} placeholder="Например: взрослые новички и любители; подростки от 12 лет" /></label>
          <label className={styles.field}><span className={styles.label}>С какими целями помогаете</span><textarea name="training_goals" className={styles.textarea} rows={3} value={trainingGoals} onChange={event => setTrainingGoals(event.target.value)} maxLength={1000} placeholder="Например: улучшить бросок, увереннее вести мяч, подготовиться к сезону" /></label>
        </div>}
        {flow.step === 2 && <div className={styles.fieldGrid}>
          <label className={styles.field}><span className={styles.label}>Где проходят занятия</span><textarea name="training_locations" className={styles.textarea} rows={3} value={trainingLocations} onChange={event => setTrainingLocations(event.target.value)} maxLength={800} placeholder="Например: Москва, район Сокол, зал у метро; также онлайн" /><small className={styles.subtitle}>Город, стоимость и формат конкретного занятия указываются в объявлении.</small></label>
          <label className={styles.field}><span className={styles.label}>Как проходит первая тренировка</span><textarea name="first_session" className={styles.textarea} rows={4} value={firstSession} onChange={event => setFirstSession(event.target.value)} maxLength={1500} placeholder="Знакомимся, обсуждаем цель, оцениваем подготовку и пробуем упражнения. В конце обсуждаем план." /></label>
          <label className={styles.field}><span className={styles.label}>Опыт и о себе</span><textarea name="description" className={styles.textarea} value={description} onChange={event => setDescription(event.target.value)} maxLength={4100} placeholder="Ваш подход к занятиям и опыт работы со спортсменами" /></label></div>}
      </fieldset>
      <div className={wizard.actions}>
        {flow.step > 0 && <button type="button" className={styles.buttonSecondary} disabled={flow.saving} onClick={flow.back}>Назад</button>}
        <button type="submit" className={styles.buttonPrimary} disabled={flow.saving}>{flow.saving ? "Сохранение…" : flow.step === 2 ? "Сохранить" : `Далее: ${STEPS[flow.step + 1]!.toLowerCase()}`}</button>
      </div>
      {onCancel && <button type="button" className={styles.wizardCancel} disabled={flow.saving} onClick={onCancel}>Отмена</button>}
    </div>
  </form>;
}
