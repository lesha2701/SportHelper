// frontend/src/components/coaches/PlayerPublicProfileScreen.tsx
import { useEffect, useState } from "react";
import { getPlayerPublicProfile, getPlayerReviews } from "../../api/players";
import { ApiError } from "../../api/client";
import { StateScreen } from "../StateScreen";
import { AuthenticatedImage } from "../shared/AuthenticatedImage";
import { ReportButton } from "../shared/ReportButton";
import { AchievementsGallery } from "../profile/AchievementsGallery";
import { SKILL_LEVEL_LABELS } from "../../types/profile";
import type { PlayerPublicProfile, PlayerReviews } from "../../types/player";
import profileStyles from "../profile/profile.module.css";
import sharedStyles from "../teams/teams.module.css";
import styles from "./coaches.module.css";
import { years } from "../../lib/plural";
import { TitleWithBack } from "../shared/BackArrow";

const stars = (n: number) => "★".repeat(n) + "☆".repeat(5 - n);

function PlayerReviewsCard({ token, playerUserId }: { token: string; playerUserId: string }) {
  const [reviews, setReviews] = useState<PlayerReviews | null>(null);

  useEffect(() => {
    // Only coaches with a booking with this player may read it; anyone else just doesn't see the block.
    getPlayerReviews(token, playerUserId)
      .then(setReviews)
      .catch(() => setReviews(null));
  }, [token, playerUserId]);

  if (reviews === null) return null;
  return (
    <div className={`${profileStyles.card} ${styles.publicSectionCard}`}>
      <h2 className={styles.publicSectionTitle}>Отзывы тренеров</h2>
      {reviews.count === 0 ? (
        <p className={profileStyles.subtitle}>Об этом игроке пока нет отзывов.</p>
      ) : (
        <>
          <p className={profileStyles.subtitle}>
            Средняя оценка: <b>{reviews.average?.toFixed(1)}</b> из 5 · отзывов: {reviews.count}
          </p>
          {reviews.reviews.map((r) => (
            <div className={styles.reviewItem} key={r.id}>
              <div className={styles.reviewHead}>
                <span>{r.coachName}</span>
                <span className={styles.reviewStars} aria-label={`${r.rating} из 5`}>
                  {stars(r.rating)}
                </span>
              </div>
              {r.text && <p className={styles.reviewText}>{r.text}</p>}
              <p className={profileStyles.subtitle}>{new Date(r.createdAt).toLocaleDateString("ru-RU")}</p>
            </div>
          ))}
        </>
      )}
      <p className={profileStyles.subtitle}>Отзывы оставляют тренеры после проведённых занятий; их видят только тренеры, у которых есть запись с этим игроком.</p>
    </div>
  );
}

type LoadState = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; profile: PlayerPublicProfile };

/** A player's profile as viewed by a coach they have a booking
 * relationship with — reachable while triaging a pending request and
 * afterward from "Записи". Read-only, same shape as the athlete's own
 * profile plus their achievements gallery. */
export function PlayerPublicProfileScreen({
  token,
  playerUserId,
  onBack,
}: {
  token: string;
  playerUserId: string;
  onBack: () => void;
}) {
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    setState({ status: "loading" });
    getPlayerPublicProfile(token, playerUserId)
      .then((profile) => setState({ status: "ready", profile }))
      .catch((err: unknown) => {
        const message =
          err instanceof ApiError && err.code === "not_found"
            ? "Игрок ещё не заполнил профиль."
            : err instanceof ApiError
              ? err.message
              : "Не удалось загрузить профиль игрока";
        setState({ status: "error", message });
      });
  }, [token, playerUserId]);

  return (
    <div className={profileStyles.screen}>
      {state.status === "loading" && <StateScreen kind="loading" title="Загрузка профиля…" />}
      {state.status === "error" && <StateScreen kind="error" title="Не удалось загрузить профиль" description={state.message} />}

      {state.status === "ready" && (() => {
        const { profile } = state;
        return (
          <>
            <div className={`${profileStyles.card} ${styles.publicHeroCard}`}>
              <div className={styles.publicProfileHero}>
                {profile.avatarFileId ? (
                  <AuthenticatedImage token={token} fileId={profile.avatarFileId} alt="" className={styles.publicProfileAvatar} zoomable />
                ) : profile.photoUrl ? (
                  <img className={styles.publicProfileAvatar} src={profile.photoUrl} alt="" />
                ) : (
                  <div className={styles.publicProfileAvatar}>{profile.fullName.charAt(0).toUpperCase()}</div>
                )}
                <div className={styles.publicProfileIdentity}>
                  <span className={styles.publicEyebrow}>Профиль игрока</span>
                  <TitleWithBack onBack={onBack}>
                    <h1 className={styles.publicProfileName}>{profile.fullName}</h1>
                  </TitleWithBack>
                  <div className={styles.publicProfileMeta}>
                    {profile.position && <span>{profile.position}</span>}
                    {profile.sport && <span>{profile.sport}</span>}
                    {profile.level && <span>{SKILL_LEVEL_LABELS[profile.level]}</span>}
                  </div>
                </div>
              </div>

              {(profile.age !== null || profile.heightCm !== null || profile.weightKg !== null) && (
                <div className={sharedStyles.statGrid}>
                  {profile.age !== null && (
                    <div className={sharedStyles.statTile}>
                      <span className={sharedStyles.statValue}>{years(profile.age)}</span>
                      <span className={sharedStyles.statLabel}>Возраст</span>
                    </div>
                  )}
                  {profile.heightCm !== null && (
                    <div className={sharedStyles.statTile}>
                      <span className={sharedStyles.statValue}>{profile.heightCm} см</span>
                      <span className={sharedStyles.statLabel}>Рост</span>
                    </div>
                  )}
                  {profile.weightKg !== null && (
                    <div className={sharedStyles.statTile}>
                      <span className={sharedStyles.statValue}>{profile.weightKg} кг</span>
                      <span className={sharedStyles.statLabel}>Вес</span>
                    </div>
                  )}
                </div>
              )}

              {profile.goals && (
                <section className={styles.publicProse}>
                  <h2>Цели</h2>
                  <p>{profile.goals}</p>
                </section>
              )}
              {profile.loadRestrictions && (
                <section className={styles.publicProse}>
                  <h2>Ограничения по нагрузке</h2>
                  <p>{profile.loadRestrictions}</p>
                </section>
              )}
              <div className={styles.publicReportAction}>
                <ReportButton targetType="user" targetId={profile.userId} ownerUserId={profile.userId} label="Пожаловаться на профиль" className={styles.publicReportButton} />
              </div>
            </div>

            <PlayerReviewsCard token={token} playerUserId={profile.userId} />

            <AchievementsGallery token={token} userId={profile.userId} editable={false} />
          </>
        );
      })()}
    </div>
  );
}
