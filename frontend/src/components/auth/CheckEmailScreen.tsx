import { useRef, useState, type FormEvent } from "react";
import { resendVerification, verifyEmail } from "../../api/auth";
import { useAuth } from "../../context/AuthContext";
import { navigate } from "../../router";
import { Link } from "../Link";
import { StepProgress } from "../shared/StepProgress";
import wizard from "../shared/StepProgress.module.css";
import { Icon } from "../shared/Icon";
import { AuthLayout } from "./AuthLayout";
import { Notice, TextField } from "./fields";
import { toFormError, useCooldown, type FormError } from "./authForm";
import styles from "./auth.module.css";

/** "Check your mail" - where everyone lands after signing up or claiming an
 * account. Never a dead end: resend, fix a mistyped address, or go sign in. */
export function CheckEmailScreen({
  email,
  onChangeEmail,
  next = null,
  coach = false,
  confirmationPassword,
  steps, onBack, codeValue, onCodeChange,
}: {
  email: string;
  onChangeEmail?: () => void;
  /** Where the person was heading; carried through the confirmation email. */
  next?: string | null;
  coach?: boolean;
  /** Kept only in the current registration tab; never stored in the browser. */
  confirmationPassword?: string;
  steps?: readonly string[];
  onBack?: () => void;
  codeValue?: string;
  onCodeChange?: (code: string) => void;
}) {
  const { signIn } = useAuth();
  const [localCode, setLocalCode] = useState("");
  const code = codeValue ?? localCode;
  const setCode = (value: string) => { setLocalCode(value); onCodeChange?.(value); };
  const [verifying, setVerifying] = useState(false);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<FormError | null>(null);
  const cooldown = useCooldown(60);
  const pending = useRef(false);

  const confirmCode = async (event: FormEvent) => {
    event.preventDefault();
    if (pending.current) return;
    if (!confirmationPassword || !/^\d{6}$/.test(code)) { setError({ message: 'Введите шестизначный код из письма.', field: null, code: 'invalid_code', retryAfter: null }); return; }
    pending.current = true;
    setVerifying(true); setError(null);
    try {
      const result = await verifyEmail(code, confirmationPassword, email);
      if (result.session) { signIn(result.session); navigate(next ?? '/', { replace: true }); }
      else navigate('/login', { replace: true });
    } catch (err) { setError(toFormError(err)); }
    finally { pending.current = false; setVerifying(false); }
  };

  const resend = async () => {
    if (pending.current) return;
    pending.current = true;
    setSending(true);
    setError(null);
    try {
      await resendVerification(email, next);
      setCode("");
      setSent(true);
      cooldown.start();
    } catch (err) {
      setError(toFormError(err));
    } finally {
      pending.current = false;
      setSending(false);
    }
  };

  return (
    <AuthLayout title="Проверьте почту">
      {steps && <StepProgress steps={steps} current={3} title="Подтвердите почту" description="Последний шаг — введите код из письма. Он действует 15 минут." />}
      <div className={styles.statusIcon}>
        <Icon name="mail" size={30} />
      </div>
      <p className={styles.lead} style={{ margin: 0 }}>
        {confirmationPassword ? <>Мы отправили шестизначный код на <span className={styles.address}>{email}</span>. Введите его ниже — {coach ? 'заявка сразу появится на проверке' : 'вы сразу попадёте в приложение'}.</> : <>Мы отправили письмо со ссылкой на <span className={styles.address}>{email}</span>. Откройте его, нажмите «Подтвердить email» и введите пароль — вы сразу попадёте в приложение. Ссылка действует 24 часа.</>}
      </p>

      <div className={styles.stack}>
        {confirmationPassword && <form className={styles.form} onSubmit={confirmCode}>
          <TextField label="Код из письма" type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={event => { setCode(event.target.value.replace(/\D/g, '').slice(0, 6)); setError(null); }} disabled={verifying || sending} required />
          <button type="submit" className={styles.primary} disabled={verifying || sending || code.length !== 6}>{verifying ? 'Проверяем…' : 'Подтвердить почту'}</button>
        </form>}
        {sent && cooldown.remaining > 0 && <Notice kind="success">Письмо отправлено ещё раз. Введите код из последнего письма; проверьте и папку «Спам».</Notice>}
        {error && <Notice kind="danger">{error.message}</Notice>}
        <button type="button" className={styles.secondary} onClick={resend} disabled={verifying || sending || cooldown.remaining > 0}>
          {cooldown.remaining > 0 ? `Отправить ещё раз (${cooldown.remaining})` : sending ? "Отправляем…" : "Отправить письмо ещё раз"}
        </button>
        {onBack && <div className={wizard.actions}><button type="button" className={styles.secondary} disabled={verifying || sending} onClick={onBack}>Назад</button></div>}
        {!confirmationPassword && <Link to={`/login?email=${encodeURIComponent(email)}${next ? `&next=${encodeURIComponent(next)}` : ""}`} className={styles.primary}>Я подтвердил — войти</Link>}
      </div>

      <p className={styles.footerLine}>
        Письмо не приходит?{" "}
        {onChangeEmail ? (
          <button type="button" className={styles.linkButton} disabled={verifying || sending} onClick={onChangeEmail}>
            Изменить адрес
          </button>
        ) : (
          <Link to="/register" className={styles.link}>
            Зарегистрироваться заново
          </Link>
        )}
      </p>
    </AuthLayout>
  );
}
