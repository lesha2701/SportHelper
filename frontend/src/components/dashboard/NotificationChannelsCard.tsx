import { useState } from "react";
import { startTelegramLink, startVkLink } from "../../api/auth";
import { useOptionalAuth } from "../../context/AuthContext";
import { useTelegramEnabled, useVkEnabled } from "../../features";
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
  const telegramEnabled = useTelegramEnabled();
  const linked = auth?.state.status === "ready" && auth.state.user.vkLinked;
  const telegramLinked = auth?.state.status === "ready" && auth.state.user.telegramLinked;
  const [link, setLink] = useState<VkLink | null>(null);
  const [telegramUrl, setTelegramUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const showVk = vkEnabled && !linked;
  const showTelegram = telegramEnabled && !telegramLinked;
  if (!auth || (!showVk && !showTelegram)) return null;

  const connect = async (channel: "vk" | "telegram") => {
    setBusy(true);
    setError(null);
    try {
      if (channel === "telegram") {
        setTelegramUrl((await startTelegramLink()).botUrl);
      } else {
        setLink(await startVkLink());
      }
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
        {showVk && <div className={styles.notificationChannel}>
          <div className={styles.notificationChannelMark} aria-hidden="true">VK</div>
          <div className={styles.notificationChannelText}>
            <strong>ВКонтакте</strong>
            <span>Уведомления будут приходить в личные сообщения нашего сообщества.</span>
          </div>
          {!link ? (
            <button type="button" className={styles.quickAction} onClick={() => void connect("vk")} disabled={busy}>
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
        </div>}
        {showTelegram && <div className={styles.notificationChannel}>
          <div className={styles.notificationChannelMark} aria-hidden="true"><Icon name="send" size={20} /></div>
          <div className={styles.notificationChannelText}>
            <strong>Telegram</strong>
            <span>Уведомления будут приходить в личный чат с ботом.</span>
          </div>
          {!telegramUrl ? (
            <button type="button" className={styles.quickAction} onClick={() => void connect("telegram")} disabled={busy}>
              Подключить Telegram
            </button>
          ) : (
            <div className={styles.notificationLinkSteps}>
              <div className={styles.notificationLinkInstruction}>
                <strong>Осталось подключить Telegram</strong>
                <span>Откройте бота, нажмите «Запустить» и подтвердите подключение. Затем вернитесь сюда.</span>
              </div>
              <div className={styles.notificationStepActions} aria-label="Шаги подключения Telegram">
                <a className={styles.notificationStepButton} href={telegramUrl} target="_blank" rel="noopener noreferrer">
                  <span>1</span> Открыть бота
                </a>
                <button type="button" className={styles.notificationStepButton} onClick={() => void auth.refreshUser()}>
                  <span>2</span> Я подтвердил
                </button>
                <button type="button" className={styles.notificationStepButton} onClick={() => void connect("telegram")} disabled={busy}>
                  Получить новую ссылку
                </button>
              </div>
            </div>
          )}
        </div>}
      </div>
      {error && <p className={styles.notificationChannelsError} role="alert">{error}</p>}
    </section>
  );
}
