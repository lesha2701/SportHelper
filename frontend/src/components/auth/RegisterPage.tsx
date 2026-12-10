import { useEffect, useRef, useState, type FormEvent } from "react";
import type { ApplicationDetails } from "../../api/coachApplications";
import { register } from "../../api/auth";
import type { Role } from "../../types/user";
import { loginUrl, safeNext, useLocation } from "../../router";
import { Link } from "../Link";
import { Icon } from "../shared/Icon";
import { MultiFilePicker } from "../shared/FilePicker";
import { StepProgress } from "../shared/StepProgress";
import wizard from "../shared/StepProgress.module.css";
import { AuthLayout } from "./AuthLayout";
import { CheckEmailScreen } from "./CheckEmailScreen";
import { SportSelect } from "../shared/SportSelect";
import { Checkbox, Notice, PASSWORD_MIN_LENGTH, PasswordField, RequiredMark, TextField } from "./fields";
import { looksLikeEmail, toFormError } from "./authForm";
import { ConsentChecks, type ConsentState } from "./ConsentChecks";
import { CONSENTS_BY_ROLE, DOCUMENTS, type ConsentKey } from "../../legal/documents";
import styles from "./auth.module.css";

type Field = "firstName" | "lastName" | "email" | "password" | "passwordConfirm" | "role" | "sport" | "qualification" | "experience" | "links" | "inn" | "selfEmployed" | "documents";
type Errors = Partial<Record<Field, string>>;
const SERVER_FIELD: Record<string, Field> = {
  first_name: "firstName", last_name: "lastName", email: "email", password: "password", password_confirm: "passwordConfirm",
  role: "role", sport: "sport", qualification: "qualification", experience: "experience", links: "links",
  inn: "inn", self_employed_confirmed: "selfEmployed", documents: "documents",
};
const COACH_STEPS = ["Аккаунт", "Опыт", "Проверка", "Почта"];
const PLAYER_STEPS = ["Знакомство", "Аккаунт", "Согласия", "Почта"];

export function RegisterPage() {
  const { search } = useLocation();
  const next = safeNext(new URLSearchParams(search).get("next"));
  const preset = new URLSearchParams(search).get("role");
  const [role, setRole] = useState<Role | null>(preset === "coach" || preset === "player" ? preset : null);
  const [selectingRole, setSelectingRole] = useState(!role);
  const [step, setStep] = useState(0);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [coachDetails, setCoachDetails] = useState<ApplicationDetails>({ sport: "", qualification: "", experience: "", about: "", links: [], inn: "", self_employed_confirmed: false });
  const [linksText, setLinksText] = useState("");
  // The entire draft (including File objects and password) stays in this component's memory only.
  const [coachDocuments, setCoachDocuments] = useState<File[]>([]);
  const [consents, setConsents] = useState<ConsentState>({});
  const [consentErrors, setConsentErrors] = useState<Partial<Record<ConsentKey, string>>>({});
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [emailTaken, setEmailTaken] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const busy = useRef(false);
  const [revision, setRevision] = useState(0);
  const [sentRevision, setSentRevision] = useState(-1);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [confirmationCode, setConfirmationCode] = useState("");
  const form = useRef<HTMLFormElement>(null);
  const coach = role === "coach";
  const steps = coach ? COACH_STEPS : PLAYER_STEPS;
  const links = linksText.split("\n").map(value => value.trim()).filter(Boolean);
  const clearError = (field: Field) => setErrors(current => ({ ...current, [field]: undefined }));
  const fieldStep = (field: Field) => {
    if (["firstName", "lastName", "role"].includes(field)) return 0;
    if (["email", "password", "passwordConfirm"].includes(field)) return coach ? 0 : 1;
    return ["sport", "qualification", "experience"].includes(field) ? 1 : 2;
  };
  useEffect(() => {
    if (Object.values(errors).some(Boolean) || Object.values(consentErrors).some(Boolean)) {
      form.current?.querySelector<HTMLElement>('[aria-invalid="true"], [data-step-error]')?.focus();
    }
  }, [errors, consentErrors, step]);

  const chooseRole = (selected: Role) => {
    if (selected !== role) { setConsents({}); setRevision(value => value + 1); }
    setRole(selected); setSelectingRole(false); setStep(0);
    setErrors({}); setConsentErrors({}); setFormError(null);
  };
  const validateStep = (index: number): Errors => {
    const found: Errors = {};
    if (!role) found.role = "Выберите, кто вы: игрок или тренер.";
    if (index === 0 && !firstName.trim()) found.firstName = "Укажите имя.";
    if (index === (coach ? 0 : 1)) {
      if (!looksLikeEmail(email)) found.email = "Введите email полностью, например name@example.com.";
      if ([...password].length < PASSWORD_MIN_LENGTH) found.password = `Пароль слишком короткий: минимум ${PASSWORD_MIN_LENGTH} символов.`;
      if (password !== passwordConfirm) found.passwordConfirm = "Пароли не совпадают.";
    }
    if (coach && index === 1) {
      if (!coachDetails.sport.trim()) found.sport = "Выберите вид спорта.";
      if (!coachDetails.qualification.trim()) found.qualification = "Укажите квалификацию.";
      if (!coachDetails.experience.trim()) found.experience = "Расскажите об опыте работы.";
    }
    if (coach && index === 2) {
      if (!/^\d{12}$/.test(coachDetails.inn)) found.inn = "Укажите ИНН физического лица: 12 цифр.";
      if (!coachDetails.self_employed_confirmed) found.selfEmployed = "Подтвердите статус самозанятого.";
      if (!coachDocuments.length) found.documents = "Приложите документ о квалификации.";
      else if (coachDocuments.length > 3 || coachDocuments.some(file => file.size > 10 * 1024 * 1024 || file.size === 0)) found.documents = "Приложите не более трёх непустых файлов размером до 10 МБ каждый.";
      else if (coachDocuments.some(file => !/\.(pdf|jpe?g|png|webp)$/i.test(file.name))) found.documents = "Подойдут PDF, JPG, PNG или WebP.";
      if (links.length > 5 || links.some(link => !/^https:\/\/[^\s/]+/i.test(link))) found.links = "Укажите не более пяти ссылок, каждая должна начинаться с https://.";
    }
    return found;
  };
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy.current) return;
    setFormError(null);
    const found = validateStep(step);
    setErrors(found);
    if (Object.keys(found).length) return;
    if (step < 2) { setStep(step + 1); return; }
    // Revalidate the complete draft before the only registration request.
    for (let index = 0; index < 3; index++) {
      const earlier = validateStep(index);
      if (Object.keys(earlier).length) { setErrors(earlier); setStep(index); return; }
    }
    if (!role) return;
    const missing: Partial<Record<ConsentKey, string>> = {};
    for (const consent of CONSENTS_BY_ROLE[role]) {
      if (!consents[consent.key]) missing[consent.key] = "Без этой отметки зарегистрироваться нельзя.";
    }
    setConsentErrors(missing);
    if (Object.keys(missing).length) return;
    if (sentTo && sentRevision === revision) { setStep(3); return; }
    busy.current = true; setSubmitting(true); setEmailTaken(false);
    try {
      const result = await register({
        firstName: firstName.trim(), lastName: lastName.trim(), email: email.trim(), password, passwordConfirm, role, next,
        consents: CONSENTS_BY_ROLE[role].map(consent => ({ key: consent.key, documents: consent.documents.map(key => ({ key, version: DOCUMENTS[key].version })) })),
        ...(coach ? { coachDetails: { ...coachDetails, links }, coachDocuments } : {}),
      });
      setSentTo(result.email); setSentRevision(revision); setConfirmationCode(""); setStep(3);
    } catch (err) {
      const failure = toFormError(err);
      const field = failure.field ? SERVER_FIELD[failure.field] : undefined;
      if (field) { setErrors({ [field]: failure.message }); setStep(fieldStep(field)); }
      else setFormError(failure.message);
      setEmailTaken(failure.code === "email_taken");
    } finally { busy.current = false; setSubmitting(false); }
  };

  if (sentTo && step === 3) {
    return <CheckEmailScreen email={sentTo} next={next} coach={coach} confirmationPassword={password}
      steps={steps} codeValue={confirmationCode} onCodeChange={setConfirmationCode}
      onBack={() => setStep(2)} onChangeEmail={() => { setStep(coach ? 0 : 1); setEmailTaken(false); }} />;
  }
  if (selectingRole) {
    return <AuthLayout title="Создать аккаунт" lead="Выберите свою роль. Дальше — всего четыре коротких шага.">
      <div className={styles.roleGroup} role="radiogroup" aria-labelledby="role-legend">
        <p id="role-legend" className={styles.rolesLegend}>Кто вы? Роль выбирается один раз и потом не меняется</p>
        <div className={styles.roles}>{([
          ["player", "Я игрок", "Ищу тренера, веду тренировки и статистику", "user"],
          ["coach", "Я тренер", "Провожу занятия и принимаю записи", "users"],
        ] as const).map(([value, title, hint, icon]) => <label key={value} className={`${styles.role} ${role === value ? styles.roleActive : ""}`}>
          <input type="radio" name="role" className={styles.roleInput} checked={role === value} onClick={() => { if (role === value) chooseRole(value); }} onChange={() => chooseRole(value)} />
          <span className={styles.roleName}><Icon name={icon} size={17} />{title}</span><span className={styles.roleHint}>{hint}</span>
        </label>)}</div>
      </div>
      <p className={styles.footerLine}>Уже есть аккаунт? <Link to={loginUrl(next)} className={styles.link}>Войти</Link></p>
    </AuthLayout>;
  }

  const titles = coach ? ["Создайте аккаунт", "Расскажите о своём опыте", "Подтвердите данные"] : ["Давайте познакомимся", "Создайте аккаунт", "Завершите регистрацию"];
  const descriptions = coach ? ["Начнём с основных данных. Они сразу попадут в ваш профиль.", "Эти сведения помогут нам проверить заявку и подготовить вашу карточку.", "Документы и ИНН увидят только администраторы при проверке и вы. В публичном профиле их не будет."] : ["Имя сразу подставится в вашу карточку спортсмена. Фамилия — по желанию.", "Почта нужна для подтверждения и входа в аккаунт.", "Проверьте данные и отметьте необходимые согласия. Осталось подтвердить почту."];
  const nameFields = <div className={styles.row2}>
    <TextField label="Имя" required maxLength={100} name="given-name" autoComplete="given-name" value={firstName} onChange={event => { setFirstName(event.target.value); clearError("firstName"); }} error={errors.firstName} disabled={submitting} />
    <TextField label="Фамилия" maxLength={100} name="family-name" autoComplete="family-name" value={lastName} onChange={event => { setLastName(event.target.value); clearError("lastName"); }} error={errors.lastName} disabled={submitting} />
  </div>;
  const credentials = <>
    <TextField label="Email" required type="email" name="email" autoComplete="username" inputMode="email" value={email} onChange={event => { setEmail(event.target.value); clearError("email"); setEmailTaken(false); }} error={errors.email} disabled={submitting} placeholder="name@example.com" />
    {emailTaken && <Notice kind="info">Этот адрес уже зарегистрирован. <Link to={loginUrl(next)} className={styles.link}>Войти</Link> или <Link to="/forgot-password" className={styles.link}>восстановить пароль</Link>.</Notice>}
    <PasswordField label="Пароль" required name="new-password" autoComplete="new-password" showMeter value={password} onChange={event => { setPassword(event.target.value); clearError("password"); }} error={errors.password} hint={`Минимум ${PASSWORD_MIN_LENGTH} символов. Подойдёт фраза из нескольких слов — без особых правил.`} disabled={submitting} />
    <PasswordField label="Повторите пароль" required name="new-password-confirm" autoComplete="new-password" value={passwordConfirm} onChange={event => { setPasswordConfirm(event.target.value); clearError("passwordConfirm"); }} error={errors.passwordConfirm} disabled={submitting} />
  </>;
  return <AuthLayout wide={coach} title={coach ? "Регистрация тренера" : "Регистрация спортсмена"}>
    <StepProgress steps={steps} current={step} title={titles[step]!} description={descriptions[step]} />
    <form ref={form} className={styles.form} onSubmit={submit} onChange={() => setRevision(value => value + 1)} noValidate>
      {formError && <Notice kind="danger">{formError}</Notice>}
      <p className={styles.requiredHint}>Поля со звёздочкой (<RequiredMark />) обязательны. Остальные можно заполнить позже.</p>
      {step === 0 && nameFields}
      {step === (coach ? 0 : 1) && credentials}
      {coach && step === 1 && <section className={`${styles.stack} ${styles.coachEvidence}`} aria-label="Опыт тренера">
        <SportSelect managed value={coachDetails.sport} onChange={sport => { setCoachDetails({ ...coachDetails, sport }); clearError("sport"); }} disabled={submitting} />
        {errors.sport && <p className={styles.fieldError} role="alert" data-step-error tabIndex={-1}>{errors.sport}</p>}
        <label><span className={styles.label}>Квалификация<RequiredMark /></span><textarea required maxLength={1000} aria-invalid={!!errors.qualification} value={coachDetails.qualification} onChange={event => { setCoachDetails({ ...coachDetails, qualification: event.target.value }); clearError("qualification"); }} disabled={submitting} />{errors.qualification && <span className={styles.fieldError} role="alert">{errors.qualification}</span>}</label>
        <label><span className={styles.label}>Опыт работы<RequiredMark /></span><textarea required maxLength={2000} aria-invalid={!!errors.experience} value={coachDetails.experience} onChange={event => { setCoachDetails({ ...coachDetails, experience: event.target.value }); clearError("experience"); }} disabled={submitting} />{errors.experience && <span className={styles.fieldError} role="alert">{errors.experience}</span>}</label>
        <label><span className={styles.label}>О себе · необязательно</span><textarea maxLength={2000} value={coachDetails.about} onChange={event => setCoachDetails({ ...coachDetails, about: event.target.value })} disabled={submitting} /></label>
      </section>}
      {step === 2 && <>
        {coach ? <section className={`${styles.stack} ${styles.coachEvidence}`} aria-label="Проверка тренера">
          <TextField label="ИНН" required inputMode="numeric" autoComplete="off" maxLength={12} value={coachDetails.inn} onChange={event => { setCoachDetails({ ...coachDetails, inn: event.target.value.replace(/\D/g, "").slice(0, 12) }); clearError("inn"); }} error={errors.inn} disabled={submitting} hint="12 цифр. ИНН нужен для ручной проверки статуса самозанятого." />
          <Checkbox required checked={coachDetails.self_employed_confirmed} onChange={checked => { setCoachDetails({ ...coachDetails, self_employed_confirmed: checked }); clearError("selfEmployed"); }} disabled={submitting}>Подтверждаю, что зарегистрирован(а) как самозанятый(ая)</Checkbox>
          {errors.selfEmployed && <p className={styles.fieldError} role="alert" data-step-error tabIndex={-1}>{errors.selfEmployed}</p>}
          <div className={styles.field}><span className={styles.label}>Документы<RequiredMark /> (PDF, JPG, PNG, WebP; до 3 файлов по 10 МБ)</span><MultiFilePicker label="Документы" accept=".pdf,.jpg,.jpeg,.png,.webp" files={coachDocuments} onSelect={files => { setCoachDocuments(files); clearError("documents"); }} disabled={submitting} hint="Приложите документ о квалификации" />{errors.documents && <p className={styles.fieldError} role="alert" data-step-error tabIndex={-1}>{errors.documents}</p>}</div>
          <label><span className={styles.label}>Ссылки на сведения о вас · необязательно</span><textarea value={linksText} aria-invalid={!!errors.links} onChange={event => { setLinksText(event.target.value); clearError("links"); }} disabled={submitting} placeholder="По одной HTTPS-ссылке в строке" />{errors.links && <span className={styles.fieldError} role="alert">{errors.links}</span>}</label>
        </section> : <dl className={wizard.review}><div><dt>Ваше имя</dt><dd>{[firstName, lastName].filter(Boolean).join(" ")}</dd></div><div><dt>Почта для подтверждения</dt><dd>{email}</dd></div></dl>}
        <ConsentChecks role={role!} value={consents} errors={consentErrors} disabled={submitting} onChange={(key, checked) => { setConsents(current => ({ ...current, [key]: checked })); setConsentErrors(current => ({ ...current, [key]: undefined })); }} />
        <p className={wizard.hint}>{coach ? "После подтверждения почты заявка поступит на проверку. После одобрения профиль тренера будет уже заполнен." : "После подтверждения почты вы сразу попадёте в приложение."}</p>
      </>}
      <div className={wizard.actions}>
        <button type="button" className={styles.secondary} disabled={submitting} onClick={() => { setErrors({}); setConsentErrors({}); setFormError(null); if (step === 0) setSelectingRole(true); else setStep(step - 1); }}>{step === 0 ? "Изменить роль" : "Назад"}</button>
        <button type="submit" className={styles.primary} disabled={submitting}>{submitting ? "Отправляем код…" : step === 2 ? "Получить код подтверждения" : `Далее: ${steps[step + 1]!.toLowerCase()}`}</button>
      </div>
    </form>
    <p className={styles.footerLine}>Уже есть аккаунт? <Link to={loginUrl(next)} className={styles.link}>Войти</Link></p>
  </AuthLayout>;
}
