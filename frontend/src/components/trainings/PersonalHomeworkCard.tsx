import { useEffect, useState } from "react";
import { createPersonalHomework, getPersonalHomework, reviewPersonalHomework, submitPersonalHomework } from "../../api/personalHomework";
import { listMyExercises } from "../../api/exercises";
import { getPlan } from "../../api/plans";
import { listMyTemplates } from "../../api/taskTemplates";
import { ApiError } from "../../api/client";
import type { Booking } from "../../types/booking";
import type { Exercise } from "../../types/exercise";
import type { PersonalHomework } from "../../types/personalHomework";
import type { TaskTemplate } from "../../types/taskTemplate";
import { AuthenticatedImage } from "../shared/AuthenticatedImage";
import { AuthenticatedVideo } from "../shared/AuthenticatedVideo";
import { Icon } from "../shared/Icon";
import profileStyles from "../profile/profile.module.css";
import styles from "./sessionLearning.module.css";

const STATUS: Record<PersonalHomework["status"], string> = {
  assigned: "Ожидает выполнения", submitted: "На проверке у тренера",
  needs_revision: "Нужна доработка", accepted: "Принято тренером",
};

function dosage(item: { sets: number | null; reps: number | null; durationSeconds: number | null; restSeconds: number | null }): string {
  return [item.sets !== null && `${item.sets} подхода`, item.reps !== null && `${item.reps} повторений`,
    item.durationSeconds !== null && `${item.durationSeconds} сек`, item.restSeconds !== null && `отдых ${item.restSeconds} сек`]
    .filter(Boolean).join(" · ");
}

export function PersonalHomeworkCard({ token, booking, role }: { token: string; booking: Booking; role: "coach" | "athlete" }) {
  const [homework, setHomework] = useState<PersonalHomework | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [library, setLibrary] = useState<Exercise[]>([]);
  const [templates, setTemplates] = useState<TaskTemplate[]>([]);
  const [templateId, setTemplateId] = useState("");
  const [appliedTemplate, setAppliedTemplate] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [title, setTitle] = useState("Домашняя работа после занятия");
  const [instructions, setInstructions] = useState("");
  const [due, setDue] = useState("");
  const [report, setReport] = useState("");
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    getPersonalHomework(token, booking.id)
      .then((value) => { if (live) { setHomework(value); setReport(value?.athleteReport ?? ""); } })
      .catch((err: unknown) => { if (live) setError(err instanceof ApiError ? err.message : "Не удалось загрузить задание"); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [token, booking.id]);

  const openEditor = async () => {
    setEditing(true);
    setError(null);
    try {
      const items = await listMyExercises(token);
      setLibrary(items);
      try { setTemplates(await listMyTemplates(token)); }
      catch { setError("Не удалось загрузить шаблоны. Вы можете заполнить задание вручную."); }
      const plan = booking.trainingPlanId ? await getPlan(token, booking.trainingPlanId).catch(() => null) : null;
      if (plan) setSelected([...new Set(plan.exercises.map((item) => item.exerciseId))].slice(0, 10));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось открыть библиотеку");
    }
  };

  const save = async () => {
    if (!title.trim() || selected.length === 0) { setError("Укажите название и выберите хотя бы одно упражнение."); return; }
    setBusy(true); setError(null);
    try {
      const value = await createPersonalHomework(token, booking.id, {
        title: title.trim(), instructions: instructions.trim() || null,
        due_at: due ? new Date(`${due}T23:59:00`).toISOString() : null, exercise_ids: selected,
      });
      setHomework(value); setEditing(false);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Не удалось отправить задание"); }
    finally { setBusy(false); }
  };

  const applyTemplate = () => {
    const template = templates.find((item) => item.id === templateId);
    if (!template) return;
    setTitle(template.title);
    setInstructions(template.description ?? "");
    const available = new Set(library.map((item) => item.id));
    const ids = template.exercises.map((item) => item.exerciseId);
    setSelected(ids.filter((id) => available.has(id)).slice(0, 10));
    setAppliedTemplate(template.title);
    setError(ids.length > 10 || ids.some((id) => !available.has(id)) ? "Некоторые упражнения шаблона недоступны или превышают лимит в 10 упражнений. Проверьте выбор." : null);
  };

  const sendReport = async () => {
    if (!homework || report.trim().length < 2) { setError("Расскажите, как вы выполнили задание."); return; }
    setBusy(true); setError(null);
    try { setHomework(await submitPersonalHomework(token, homework.id, report.trim())); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Не удалось отправить отчёт"); }
    finally { setBusy(false); }
  };

  const review = async (decision: "accepted" | "needs_revision") => {
    if (!homework) return;
    if (decision === "needs_revision" && !feedback.trim()) { setError("Напишите, что нужно доработать."); return; }
    setBusy(true); setError(null);
    try { setHomework(await reviewPersonalHomework(token, homework.id, decision, feedback.trim() || null)); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Не удалось проверить задание"); }
    finally { setBusy(false); }
  };

  if (booking.status !== "confirmed" || loading) return null;
  if (!homework && role === "athlete") return null;
  if (!homework && role === "coach" && booking.trainingStatus !== "completed") return null;

  return (
    <section className={`${profileStyles.card} ${styles.homeworkCard}`} aria-label="Домашнее задание">
      <div className={styles.sectionTop}>
        <div><span className={styles.kicker}>Между занятиями</span><h2 className={styles.heading}>Домашнее задание</h2></div>
        {homework && <span className={styles.status}>{STATUS[homework.status]}</span>}
      </div>

      {!homework && !editing && (
        <div className={styles.emptyState}>
          <p>Закрепите результат занятия: выберите упражнения из библиотеки и отправьте их спортсмену.</p>
          <button type="button" className={profileStyles.buttonPrimary} onClick={() => void openEditor()}>
            <Icon name="plus" size={17} /> Назначить задание
          </button>
        </div>
      )}

      {!homework && editing && (
        <div className={styles.formStack}>
          {templates.length > 0 && <div className={styles.templatePicker}>
            <label className={styles.field}>Начать с шаблона
            <select className={profileStyles.select} value={templateId} onChange={(event) => setTemplateId(event.target.value)}>
              <option value="">Выберите шаблон</option>
              {templates.map((template) => <option key={template.id} value={template.id}>{template.title}</option>)}
            </select>
            </label>
            {templateId && <div className={styles.templatePreview}>
              {templates.find((item) => item.id === templateId)?.description && <p>{templates.find((item) => item.id === templateId)?.description}</p>}
              <span>Упражнения: {templates.find((item) => item.id === templateId)?.exercises.map((item) => item.exerciseName || "Упражнение").join(", ") || "не добавлены"}</span>
              <button type="button" className={profileStyles.buttonSecondary} onClick={applyTemplate}>Применить шаблон</button>
            </div>}
            <p className={styles.hint}>{appliedTemplate ? `Применён шаблон «${appliedTemplate}».` : "Шаблон заполнит название, описание и упражнения."} Перед отправкой всё можно изменить.</p>
          </div>}
          <label className={styles.field}>Название<input className={profileStyles.input} value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} /></label>
          <label className={styles.field}>Что нужно сделать<textarea className={profileStyles.textarea} value={instructions} maxLength={2000} onChange={(e) => setInstructions(e.target.value)} placeholder="Например, на что обратить внимание при выполнении" /></label>
          <label className={styles.field}>Срок выполнения<input className={profileStyles.input} type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
          <div className={styles.field}>
            <strong>Упражнения из библиотеки · {selected.length}/10</strong>
            {booking.trainingPlanId && !appliedTemplate && <p className={styles.hint}>Упражнения из плана занятия уже отмечены. Можно изменить выбор.</p>}
            <input className={profileStyles.input} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Найти упражнение" aria-label="Найти упражнение" />
            {library.length === 0 && <p className={styles.hint}>В библиотеке пока нет упражнений. Добавьте их перед назначением.</p>}
            <div className={styles.pickerList}>
              {library.filter((item) => item.name.toLowerCase().includes(search.toLowerCase())).map((item) => (
                <label className={styles.pickerItem} key={item.id}>
                  <input type="checkbox" checked={selected.includes(item.id)} disabled={!selected.includes(item.id) && selected.length >= 10}
                    onChange={(e) => setSelected((previous) => e.target.checked ? [...previous, item.id] : previous.filter((id) => id !== item.id))} />
                  <span><strong>{item.name}</strong><small>{dosage(item) || item.sport}</small></span>
                </label>
              ))}
            </div>
          </div>
          <div className={styles.actions}>
            <button type="button" className={profileStyles.buttonPrimary} disabled={busy || selected.length === 0} onClick={() => void save()}>Отправить спортсмену</button>
            <button type="button" className={profileStyles.buttonSecondary} disabled={busy} onClick={() => setEditing(false)}>Отмена</button>
          </div>
        </div>
      )}

      {homework && (
        <>
          <div className={styles.homeworkIntro}>
            <strong>{homework.title}</strong>
            {homework.dueAt && <span>До {new Date(homework.dueAt).toLocaleDateString("ru-RU")}</span>}
            {homework.instructions && <p>{homework.instructions}</p>}
          </div>
          <div className={styles.exerciseGrid}>
            {homework.exercises.map((item, index) => (
              <details className={styles.exercise} key={item.exerciseId}>
                <summary><span className={styles.exerciseNumber}>{String(index + 1).padStart(2, "0")}</span><span><strong>{item.name}</strong><small>{dosage(item) || "Откройте технику выполнения"}</small></span><Icon name="chevron-right" size={18} /></summary>
                <div className={styles.exerciseBody}>
                  {item.description && <p>{item.description}</p>}
                  {item.technique && <p><b>Техника:</b> {item.technique}</p>}
                  {item.commonMistakes && <p><b>Частые ошибки:</b> {item.commonMistakes}</p>}
                  {item.warnings && <p><b>Важно:</b> {item.warnings}</p>}
                  {item.photoFileId && <AuthenticatedImage token={token} fileId={item.photoFileId} alt={item.name} className={styles.exerciseMedia} zoomable />}
                  {item.videoFileId && <AuthenticatedVideo token={token} fileId={item.videoFileId} className={styles.exerciseMedia} />}
                </div>
              </details>
            ))}
          </div>
          {homework.coachFeedback && <div className={styles.feedback}><strong>Комментарий тренера</strong><p>{homework.coachFeedback}</p></div>}
          {homework.athleteReport && <div className={styles.feedback}><strong>Отчёт спортсмена</strong><p>{homework.athleteReport}</p></div>}
          {role === "athlete" && (homework.status === "assigned" || homework.status === "needs_revision") && (
            <div className={styles.formStack}>
              <label className={styles.field}>Как прошло выполнение<textarea className={profileStyles.textarea} value={report} maxLength={2000} onChange={(e) => setReport(e.target.value)} placeholder="Что получилось, сколько подходов сделали, что было сложно" /></label>
              <button type="button" className={profileStyles.buttonPrimary} disabled={busy || report.trim().length < 2} onClick={() => void sendReport()}>Отправить отчёт тренеру</button>
            </div>
          )}
          {role === "coach" && homework.status === "submitted" && (
            <div className={styles.formStack}>
              <label className={styles.field}>Обратная связь<textarea className={profileStyles.textarea} value={feedback} maxLength={2000} onChange={(e) => setFeedback(e.target.value)} placeholder="Что получилось хорошо и что улучшить" /></label>
              <div className={styles.actions}>
                <button type="button" className={profileStyles.buttonPrimary} disabled={busy} onClick={() => void review("accepted")}>Принять</button>
                <button type="button" className={profileStyles.buttonSecondary} disabled={busy || !feedback.trim()} onClick={() => void review("needs_revision")}>Вернуть на доработку</button>
              </div>
            </div>
          )}
        </>
      )}
      {error && <p className={profileStyles.error} role="alert">{error}</p>}
    </section>
  );
}
