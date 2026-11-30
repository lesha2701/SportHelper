import { useState } from "react";
import { startVkLink } from "../../api/auth";
import { useOptionalAuth } from "../../context/AuthContext";
import { useVkEnabled } from "../../features";
import { Icon } from "../shared/Icon";
import styles from "./dashboard.module.css";

type VkLink = { code: string; groupUrl: string };

/**
 * A dashboard entry point for external notification channels. New channels
 * (Telegram, MAX) are intentionally separate cards here, rather than a new
 * dashboard block, so adding one does not change the page hierarchy.
 */
export function NotificationChannelsCard() {
  const auth = useOptionalAuth();
  const vkEnabled = useVkEnabled();
  const linked = auth?.state.status === "ready" && auth.state.user.vkLinked;
  const [link, setLink] = useState<VkLink | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!auth || !vkEnabled || linked) return null;

  const connect = async () => {
    setBusy(true);
    setError(null);
    try {
      setLink(await startVkLink());
    } catch {
      setError("Не удалось подготовить подключение. Попробуйте ещё раз.");
    } finally {
      setBusy(false);
    }
  };

  const copyCode = async () => {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link.code);
    } catch {
      setError("Не удалось скопировать код. Скопируйте его вручную.");
    }
  };

  return (
    <section className={`${styles.notificationChannels} ${styles.span12}`} aria-labelledby="notification-channels-title">
      <div className={styles.notificationChannelsIntro}>
        <span className={styles.notificationChannelsIcon}><Icon name="bell" size={22} /></span>
        <div>
          <p className={styles.notificationChannelsKicker}>Уведомления без рекламы</p>
          <h2 id="notification-channels-title" className={styles.notificationChannelsTitle}>Будьте в курсе важного</h2>
          <p className={styles.notificationChannelsDescription}>
            Получайте только новые заявки, изменения записи и напоминания о тренировках. Рекламных рассылок не будет.
          </p>
        </div>
      </div>

      <div className={styles.notificationChannelList}>
        <div className={styles.notificationChannel}>
          <div className={styles.notificationChannelMark} aria-hidden="true">VK</div>
          <div className={styles.notificationChannelText}>
            <strong>ВКонтакте</strong>
            <span>Уведомления будут приходить в личные сообщения нашего сообщества.</span>
          </div>
          {!link ? (
            <button type="button" className={styles.quickAction} onClick={() => void connect()} disabled={busy}>
              <Icon name="message" size={16} />
              {busy ? "Готовим…" : "Подключить"}
            </button>
          ) : (
            <div className={styles.notificationLinkSteps}>
              <div className={styles.notificationLinkInstruction}>
                <strong>Осталось подключить ВКонтакте</strong>
                <span>Скопируйте код, откройте личные сообщения сообщества, нажмите «Написать сообщение» и отправьте его. Затем вернитесь сюда.</span>
                <code>{link.code}</code>
              </div>
              <div className={styles.notificationStepActions} aria-label="Шаги подключения ВКонтакте">
                <button type="button" className={styles.notificationStepButton} onClick={() => void copyCode()}>
                  <span>1</span> Скопировать код
                </button>
                <a className={styles.notificationStepButton} href={link.groupUrl} target="_blank" rel="noopener noreferrer">
                  <span>2</span> Открыть сообщество
                </a>
                <button type="button" className={styles.notificationStepButton} onClick={() => void auth.refreshUser()}>
                  <span>3</span> Я отправил код
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
      {error && <p className={styles.notificationChannelsError} role="alert">{error}</p>}
    </section>
  );
}
