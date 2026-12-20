// frontend/src/components/coaches/CoachPublicProfileScreen.tsx
import { ProBadge } from "../shared/ProBadge";
import { useEffect, useState } from "react";
import { getCoachPublicProfile, listCoachPublicListings, listCoachPublicReviews } from "../../api/coaches";
import { ApiError } from "../../api/client";
import { StateScreen } from "../StateScreen";
import { Icon } from "../shared/Icon";
import { AuthenticatedImage } from "../shared/AuthenticatedImage";
import { ReportButton } from "../shared/ReportButton";
import { AchievementsGallery } from "../profile/AchievementsGallery";
import type { CoachPublicProfile } from "../../types/coach";
import type { CoachListingCard, CoachReview } from "../../types/coachListing";
import profileStyles from "../profile/profile.module.css";
import styles from "./coaches.module.css";
import { count, years } from "../../lib/plural";
import { TitleWithBack } from "../shared/BackArrow";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | {
      status: "ready";
      profile: CoachPublicProfile;
      listings: CoachListingCard[];
      reviews: CoachReview[];
    };

/** A coach's own public profile — reachable from the "Тренеры" marketplace
 * tab. Unlike ListingPublicProfileScreen (scoped to one bookable listing),
 * this shows the coach as a whole: avatar, experience, "о себе", their
 * achievements gallery, and blocks for all their listings and reviews. */
export function CoachPublicProfileScreen({
  token,
  coachUserId,
  onBack,
  onOpenListing,
}: {
  token: string;
  coachUserId: string;
  onBack: () => void;
  onOpenListing: (listingId: string) => void;
}) {
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    setState({ status: "loading" });
    Promise.all([
      getCoachPublicProfile(token, coachUserId),
      listCoachPublicListings(token, coachUserId),
      listCoachPublicReviews(token, coachUserId),
    ])
      .then(([profile, listings, reviews]) => setState({ status: "ready", profile, listings, reviews }))
      .catch((err: unknown) => {
        const message = err instanceof ApiError ? err.message : "Не удалось загрузить профиль тренера";
        setState({ status: "error", message });
      });
  }, [token, coachUserId]);

  return (
    <div className={profileStyles.screen}>
      {state.status === "loading" && <StateScreen kind="loading" title="Загрузка профиля…" />}
      {state.status === "error" && <StateScreen kind="error" title="Не удалось загрузить профиль" description={state.message} />}

      {state.status === "ready" && (() => {
        const { profile, listings, reviews } = state;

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
                  <span className={styles.publicEyebrow}>Профиль тренера</span>
                  <TitleWithBack onBack={onBack}>
                    <h1 className={styles.publicProfileName}>
                      {profile.fullName}
                      {profile.isPro && <ProBadge />}
                    </h1>
                  </TitleWithBack>
                  <div className={styles.publicProfileMeta}>
                    {profile.specialization && <span>{profile.specialization}</span>}
                    {profile.sport && <span>{profile.sport}</span>}
                    {profile.experienceYears !== null && <span>{years(profile.experienceYears)} опыта</span>}
                    {profile.averageRating !== null && <span><span className={styles.starRating}>★ {profile.averageRating.toFixed(1)}</span> · {count(profile.reviewCount, "отзыв", "отзыва", "отзывов")}</span>}
                  </div>
                </div>
              </div>

              {profile.description && (
                <section className={styles.publicProse}>
                  <h2>О тренере</h2>
                  <p>{profile.description}</p>
                </section>
              )}
              <div className={styles.coachDetailsGrid}>
                {[["Кому подойдут занятия", profile.targetAudience], ["С какими целями помогу", profile.trainingGoals], ["Где тренируемся", profile.trainingLocations], ["Первая тренировка", profile.firstSession]].filter(([, text]) => text?.trim()).map(([title, text]) => <section key={title} className={styles.coachDetailCard}><h2>{title}</h2><p>{text}</p></section>)}
              </div>
              <div className={styles.publicReportAction}>
                <ReportButton targetType="user" targetId={profile.userId} ownerUserId={profile.userId} label="Пожаловаться на профиль" className={styles.publicReportButton} />
              </div>
            </div>

            <AchievementsGallery token={token} userId={profile.userId} editable={false} />

            <div className={`${profileStyles.card} ${styles.publicSectionCard}`}>
              <h2 className={styles.publicSectionTitle}>Объявления</h2>
              {listings.length === 0 && <p className={profileStyles.subtitle}>Пока нет опубликованных объявлений.</p>}
              {listings.map((listing) => (
                <button
                  key={listing.id}
                  type="button"
                  className={styles.publicListingRow}
                  onClick={() => onOpenListing(listing.id)}
                >
                  <div className={styles.publicListingText}>
                    <strong>{listing.title}</strong>
                    <span>
                      {listing.pricePerSession !== null ? `${listing.pricePerSession.toLocaleString("ru-RU")} ${listing.currency === "RUB" ? "₽" : listing.currency}` : "Цена не указана"}
                      {listing.location ? ` · ${listing.location}` : ""}
                    </span>
                  </div>
                  <Icon name="chevron-right" size={16} />
                </button>
              ))}
            </div>

            <div className={`${profileStyles.card} ${styles.publicSectionCard}`}>
              <h2 className={styles.publicSectionTitle}>Отзывы <span>({reviews.length})</span></h2>
              {reviews.length === 0 && <p className={profileStyles.subtitle}>Пока нет отзывов.</p>}
              {reviews.map((review) => (
                <div className={styles.reviewRow} key={review.id}>
                  <div className={styles.reviewHeader}>
                    <span>{review.athleteFirstName}</span>
                    <span className={styles.starRating}>★ {review.rating}</span>
                  </div>
                  {review.text && <p className={styles.reviewText}>{review.text}</p>}
                </div>
              ))}
            </div>
          </>
        );
      })()}
    </div>
  );
}
