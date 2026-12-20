import { useCallback } from "react";
import { loginUrl, navigate, useLocation } from "../../router";
import { CoachMarketplaceScreen } from "../coaches/CoachMarketplaceScreen";
import { PublicShell } from "./PublicShell";
import styles from "./public.module.css";

/** The coach catalogue for guests. Browsing, profiles, reviews and free slots
 * are open; the moment someone tries to book, they are sent to sign in and
 * brought back to that very listing afterwards. */
export function PublicCoachesPage() {
  const { search } = useLocation();
  const params = new URLSearchParams(search);
  const listingId = params.get("listing");
  const coachId = params.get("coach");

  const requireLogin = useCallback((chosenListingId: string) => {
    navigate(loginUrl(`/?book=${encodeURIComponent(chosenListingId)}`));
  }, []);

  return (
    <PublicShell>
      <div className={styles.page}>
        <a className={styles.discoveryEntry} href="/coaches/directions"><span>Найдите тренера в своём городе</span><strong>Выбрать направление →</strong></a>
        <CoachMarketplaceScreen
          key={`${listingId ?? ""}|${coachId ?? ""}|${params.get("match") ?? ""}`}
          token=""
          guest
          onRequireLogin={requireLogin}
          initialMatchRequest={params.get("match") === "1"}
          initialCoachUserId={coachId}
          initialListingId={listingId}
        />
      </div>
    </PublicShell>
  );
}
