// frontend/src/components/coaches/CoachMarketplaceScreen.tsx
import { ProBadge } from "../shared/ProBadge";
import { useEffect, useRef, useState } from "react";
import { getListingProfile, listListings, recordListingView, setListingFavorite } from "../../api/coachListings";
import { navigateApp } from "../../appNav";
import { ApiError } from "../../api/client";
import { StateScreen } from "../StateScreen";
import { Icon } from "../shared/Icon";
import { AuthenticatedImage } from "../shared/AuthenticatedImage";
import { ListingPublicProfileScreen } from "./ListingPublicProfileScreen";
import { CoachPublicProfileScreen } from "./CoachPublicProfileScreen";
import { BookingFlow } from "./BookingFlow";
import { ListingEditScreen } from "./ListingEditScreen";
import { MatchRequestScreen } from "./MatchRequestScreen";
import { loginUrl, navigate } from "../../router";
import matchStyles from "./matchRequest.module.css";
import { useHeadingAction, useHeadingActionVisible } from "../../hooks/useHeadingAction";
import { useIsDesktop } from "../../hooks/useIsDesktop";
import { SportSelect } from "../shared/SportSelect";
import type { CoachListingCard, CoachListingFilters, CoachListingProfile } from "../../types/coachListing";
import type { Booking } from "../../types/booking";
import teamStyles from "../teams/teams.module.css";
import profileStyles from "../profile/profile.module.css";
import libStyles from "../library/library.module.css";
import styles from "./coaches.module.css";
import { count, years } from "../../lib/plural";

type View =
  | { screen: "list" }
  /** A coach starting a new listing straight from this tab. */
  | { screen: "createListing" }
  /** «Подобрать тренера»: the form for athletes who did not find who they need in the catalogue. */
  | { screen: "match" }
  | { screen: "coachProfile"; coachUserId: string }
  /** `coachUserId` is unknown when a listing is opened straight from a link. */
  | { screen: "profile"; listingId: string; coachUserId: string | null }
  /** Coming back from sign-in with a booking in mind: load the listing, then open its booking form. */
  | { screen: "resumeBooking"; listingId: string; /** Opened from a card in the list: «Назад» returns to the list, not to the listing's page. */ fromList?: boolean }
  | { screen: "booking"; listing: CoachListingProfile; fromList?: boolean }
  | { screen: "confirmed"; booking: Booking };

type ListState = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; listings: CoachListingCard[] };

/** «18 нояб., 10:00» for a slot's wall-clock start (it carries a UTC label, so it is read as UTC). */
function slotLabel(startsAt: string): string {
  return new Date(startsAt).toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
}

function ListingCardView({
  token,
  listing,
  own = false,
  onOpen,
  onBook,
  onFavorite,
  favoritePending = false,
}: {
  token: string;
  listing: CoachListingCard;
  own?: boolean;
  onOpen: () => void;
  /** Given where the card has no side panel with its own «Записаться» (phone, tablet): the card carries the button itself. */
  onBook?: () => void;
  onFavorite?: () => void;
  favoritePending?: boolean;
}) {
  const format = [listing.offersOnline && "Онлайн", listing.offersOffline && "Очно"].filter(Boolean).join(" · ");
  const facts: { label: string; value: string }[] = [
    { label: "Вид спорта", value: listing.sport },
    ...(listing.specialization ? [{ label: "Специализация", value: listing.specialization }] : []),
    ...(listing.experienceYears !== null ? [{ label: "Опыт", value: years(listing.experienceYears) }] : []),
    ...(format ? [{ label: "Формат", value: format }] : []),
    ...(listing.location ? [{ label: "Город", value: listing.location }] : []),
    ...(listing.nextAvailableSlot ? [{ label: "Ближайшее время", value: slotLabel(listing.nextAvailableSlot) }] : []),
  ];

  return (
    <div className={styles.coachCard}>
      <button type="button" className={styles.coachCardMain} onClick={onOpen}>
      <div className={styles.coachCardTop}>
        {listing.coachPhotoUrl ? (
          <img className={styles.coachAvatar} src={listing.coachPhotoUrl} alt="" />
        ) : (
          <div className={styles.coachAvatar}>{listing.coachFullName.charAt(0).toUpperCase()}</div>
        )}
        <div className={styles.coachCardWho}>
          <h3 className={styles.coachName}>
            {listing.coachFullName}
            {listing.coachIsPro && <ProBadge />}
          </h3>
          {own && <span className={styles.ownBadge}>Ваше объявление</span>}
          {own && <span className={styles.viewCount}>{count(listing.viewsCount ?? 0, "просмотр", "просмотра", "просмотров")}</span>}
        </div>
        {listing.averageRating !== null && (
          <span className={styles.coachCardRating}>
            <span className={styles.starRating}>★ {listing.averageRating.toFixed(1)}</span> ({listing.reviewCount})
          </span>
        )}
      </div>

      <div className={styles.coachCardBody}>
        <div className={styles.listingCardPhotoWrap}>
          {listing.photoFileId ? (
            <AuthenticatedImage token={token} fileId={listing.photoFileId} alt={listing.title} className={styles.listingCardPhoto} thumb />
          ) : (
            <div className={styles.listingCardPhotoPlaceholder}>
              <Icon name="image" size={28} />
            </div>
          )}
        </div>

        <div className={styles.coachCardInfo}>
          <h4 className={styles.listingTitle}>{listing.title}</h4>
          <dl className={styles.factList}>
            {facts.map((f) => (
              <div className={styles.factRow} key={f.label}>
                <dt>{f.label}</dt>
                <dd>{f.value}</dd>
              </div>
            ))}
          </dl>
          {listing.description && <p className={styles.coachDescription}>{listing.description}</p>}
          <div className={styles.coachFooterRow}>
            <span className={styles.coachPrice}>
              {listing.pricePerSession !== null ? `${listing.pricePerSession} ${listing.currency}` : "Цена не указана"}
            </span>
            {listing.pricePerSession !== null && <span className={teamStyles.teamMeta}>за занятие</span>}
          </div>
        </div>
      </div>
      </button>
      {onFavorite && !own && (
        <button
          type="button"
          className={listing.isFavorite ? `${styles.favoriteButton} ${styles.favoriteButtonOn}` : styles.favoriteButton}
          aria-label={listing.isFavorite ? `Убрать из избранного: ${listing.title}` : `В избранное: ${listing.title}`}
          aria-pressed={!!listing.isFavorite}
          disabled={favoritePending}
          onClick={onFavorite}
        >
          {listing.isFavorite ? "♥ В избранном" : "♡ В избранное"}
        </button>
      )}
      {onBook && !own && (
        <button type="button" className={`${profileStyles.buttonPrimary} ${styles.coachCardBook}`} onClick={onBook}>
          Записаться
        </button>
      )}
    </div>
  );
}

function ListingDetailPanel({
  token,
  listing,
  own = false,
  onBook,
  onOpenProfile,
}: {
  token: string;
  listing: CoachListingCard;
  own?: boolean;
  onBook: () => void;
  onOpenProfile: () => void;
}) {
  const format = [listing.offersOnline && "Онлайн", listing.offersOffline && "Очно"].filter(Boolean).join(" · ");

  return (
    <div className={libStyles.detailPanel}>
      <div className={libStyles.detailMedia}>
        {listing.photoFileId ? (
          <AuthenticatedImage token={token} fileId={listing.photoFileId} alt={listing.title} className={libStyles.detailMediaFill} zoomable />
        ) : (
          <Icon name="image" size={28} />
        )}
      </div>
      <div className={libStyles.detailBody}>
        <div>
          <span className={libStyles.detailCategory}>{listing.sport}</span>
          <h2 className={libStyles.detailTitle}>{listing.title}</h2>
        </div>
        <p className={profileStyles.subtitle} style={{ margin: 0 }}>
          {listing.coachFullName}
          {listing.coachIsPro && <ProBadge />}
          {listing.experienceYears !== null ? ` · ${years(listing.experienceYears)} опыта` : ""}
        </p>
        {listing.averageRating !== null && (
          <p className={profileStyles.subtitle} style={{ margin: 0 }}>
            <span className={styles.starRating}>★ {listing.averageRating.toFixed(1)}</span> ({count(listing.reviewCount, "отзыв", "отзыва", "отзывов")})
          </p>
        )}
        <p className={libStyles.detailDescription}>{listing.description || "Без описания."}</p>

        <div className={libStyles.detailStatsGrid}>
          <div className={libStyles.detailStatTile}>
            <span className={libStyles.detailStatValue}>{listing.pricePerSession ?? "—"}</span>
            <span className={libStyles.detailStatLabel}>{listing.pricePerSession !== null ? listing.currency : "цена"}</span>
          </div>
          <div className={libStyles.detailStatTile}>
            <span className={libStyles.detailStatValue} style={{ fontSize: 15 }}>
              {format || "—"}
            </span>
            <span className={libStyles.detailStatLabel}>формат</span>
          </div>
          <div className={libStyles.detailStatTile}>
            <span className={libStyles.detailStatValue} style={{ fontSize: 15 }}>
              {listing.location || "—"}
            </span>
            <span className={libStyles.detailStatLabel}>город</span>
          </div>
        </div>

        <div className={libStyles.detailActions}>
          {!own && (
            <button type="button" className={profileStyles.buttonPrimary} onClick={onBook}>
              Записаться
            </button>
          )}
          <button type="button" className={profileStyles.buttonSecondary} onClick={onOpenProfile}>
            Профиль
          </button>
        </div>
      </div>
    </div>
  );
}

const MAX_PRICE_CEILING = 5000;
const LISTINGS_LAYOUT_STORAGE_KEY = "coachMarketplaceListingsLayout";

type ListingsLayout = "column" | "grid3";

function loadStoredLayout(): ListingsLayout {
  try {
    const stored = window.localStorage.getItem(LISTINGS_LAYOUT_STORAGE_KEY);
    return stored === "grid3" ? "grid3" : "column";
  } catch {
    return "column";
  }
}

/** Loads the listing a returning visitor wanted to book, then shows its booking form. */
function ResumeBooking({
  token,
  listingId,
  onReady,
  onFailed,
}: {
  token: string;
  listingId: string;
  onReady: (listing: CoachListingProfile) => void;
  onFailed: () => void;
}) {
  useEffect(() => {
    let cancelled = false;
    getListingProfile(token, listingId)
      .then((listing) => !cancelled && onReady(listing))
      .catch(() => !cancelled && onFailed());
    return () => {
      cancelled = true;
    };
    // The callbacks only set state in the parent.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, listingId]);
  return <StateScreen kind="loading" title="Открываем запись…" />;
}

export function CoachMarketplaceScreen({
  token,
  initialSport = "",
  initialCoachUserId = null,
  initialListingId = null,
  initialBookListingId = null,
  initialCreateListing = false,
  initialMatchRequest = false,
  guest = false,
  onRequireLogin,
  myUserId = null,
  canCreateListing = false,
  canFavorite = false,
  createListingRequest = 0,
}: {
  token: string;
  /** Opens straight on this coach's public profile (e.g. from global search). */
  initialSport?: string;
  initialCoachUserId?: string | null;
  /** Opens straight on this listing (a shared link). */
  initialListingId?: string | null;
  /** Opens straight on this listing's booking form (returning from sign-in). */
  initialBookListingId?: string | null;
  /** Opens the new listing form directly from the coach dashboard. */
  initialCreateListing?: boolean;
  initialMatchRequest?: boolean;
  /** A visitor without an account: everything is browsable, booking asks them to sign in first. */
  guest?: boolean;
  onRequireLogin?: (listingId: string) => void;
  /** The signed-in person: their own listings are shown, marked as theirs, without a «Записаться» (nothing to book from oneself). */
  myUserId?: string | null;
  /** A coach can start a new listing from this tab. */
  canCreateListing?: boolean;
  canFavorite?: boolean;
  /** On desktop the «Создать объявление» button sits in the page heading, outside this screen; each press raises this number. */
  createListingRequest?: number;
}) {
  const isDesktop = useIsDesktop();
  const [view, setView] = useState<View>(
    initialCreateListing
      ? { screen: "createListing" }
      : initialMatchRequest
      ? { screen: "match" }
      : initialBookListingId
      ? { screen: "resumeBooking", listingId: initialBookListingId }
      : initialListingId
        ? { screen: "profile", listingId: initialListingId, coachUserId: null }
        : initialCoachUserId
          ? { screen: "coachProfile", coachUserId: initialCoachUserId }
          : { screen: "list" },
  );
  useHeadingAction(createListingRequest, () => {
    if (canCreateListing) setView({ screen: "createListing" });
  });
  useHeadingActionVisible(view.screen === "list");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [state, setState] = useState<ListState>({ status: "loading" });
  const [selectedSport, setSelectedSport] = useState<string | null>(null);
  const sport = selectedSport ?? initialSport;
  const [location, setLocation] = useState("");
  // Text, not numbers, so a field can be empty ('no limit') and typed values can exceed the slider's range.
  const [minPriceText, setMinPriceText] = useState("");
  const [maxPriceText, setMaxPriceText] = useState("");
  const [minRating, setMinRating] = useState<number | undefined>(undefined);
  const [onlineOnly, setOnlineOnly] = useState(false);
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [favoriteError, setFavoriteError] = useState<string | null>(null);
  const [favoritePendingId, setFavoritePendingId] = useState<string | null>(null);
  const loadGeneration = useRef(0);
  const [listingsLayout, setListingsLayout] = useState<ListingsLayout>(loadStoredLayout);

  const setLayout = (layout: ListingsLayout) => {
    setListingsLayout(layout);
    try {
      window.localStorage.setItem(LISTINGS_LAYOUT_STORAGE_KEY, layout);
    } catch {
      // Best-effort — a private-browsing tab or full storage just means the
      // choice doesn't persist across reloads, which is fine.
    }
  };

  // 3-per-row leaves no room for the master-detail side panel — clicking a
  // card there goes straight to the coach's profile, same as mobile.
  const showDetailPanel = isDesktop && listingsLayout === "column";

  const load = (filters: CoachListingFilters) => {
    const generation = ++loadGeneration.current;
    setState({ status: "loading" });
    listListings(token, filters)
      .then((listings) => {
        if (generation === loadGeneration.current) setState({ status: "ready", listings });
      })
      .catch((err: unknown) => {
        if (generation !== loadGeneration.current) return;
        const message = err instanceof ApiError ? err.message : "Не удалось загрузить список тренеров";
        setState({ status: "error", message });
      });
  };

  const openListing = (listing: CoachListingCard, next?: View) => {
    if (next) setView(next);
    else setSelectedId(listing.id);
    void recordListingView(token, listing.id)
      .then((viewsCount) => setState((current) => current.status === "ready"
        ? { ...current, listings: current.listings.map((item) => item.id === listing.id ? { ...item, viewsCount } : item) }
        : current))
      .catch(() => {});
  };

  const toggleFavorite = async (listing: CoachListingCard) => {
    if (favoritePendingId) return;
    const next = !listing.isFavorite;
    setFavoritePendingId(listing.id);
    setFavoriteError(null);
    try {
      await setListingFavorite(token, listing.id, next);
      setState((current) => current.status === "ready" ? {
        ...current,
        listings: current.listings
          .filter((item) => !(favoriteOnly && item.id === listing.id && !next))
          .map((item) => item.id === listing.id ? { ...item, isFavorite: next } : item),
      } : current);
    } catch (err) {
      setFavoriteError(err instanceof ApiError ? err.message : "Не удалось изменить избранное");
    } finally {
      setFavoritePendingId(null);
    }
  };

  useEffect(() => {
    applyFilters();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, initialSport]);

  const parsePrice = (text: string): number | undefined => {
    const value = Number(text.replace(",", "."));
    return text.trim() !== "" && Number.isFinite(value) && value >= 0 ? value : undefined;
  };

  const applyFilters = (
    overrides: Partial<{ sport: string; location: string; minPriceText: string; maxPriceText: string; minRating?: number; onlineOnly: boolean; favoriteOnly: boolean }> = {},
  ) => {
    const next = {
      location: overrides.location ?? location,
      minPrice: parsePrice(overrides.minPriceText ?? minPriceText),
      maxPrice: parsePrice(overrides.maxPriceText ?? maxPriceText),
      minRating: "minRating" in overrides ? overrides.minRating : minRating,
      onlineOnly: overrides.onlineOnly ?? onlineOnly,
      favoriteOnly: overrides.favoriteOnly ?? favoriteOnly,
    };
    load({
      sport: (overrides.sport ?? sport) || undefined,
      location: next.location.trim() || undefined,
      min_price: next.minPrice,
      max_price: next.maxPrice,
      min_rating: next.minRating,
      format: next.onlineOnly ? "online" : undefined,
      favorite_only: next.favoriteOnly,
    });
  };

  const resetFilters = () => {
    setSelectedSport("");
    setLocation("");
    setMinPriceText("");
    setMaxPriceText("");
    setMinRating(undefined);
    setOnlineOnly(false);
    setFavoriteOnly(false);
    load({});
  };

  if (view.screen === "createListing") {
    return (
      <ListingEditScreen
        token={token}
        listing={null}
        onBack={() => {
          setView({ screen: "list" });
          applyFilters();
        }}
      />
    );
  }

  if (view.screen === "coachProfile") {
    return (
      <CoachPublicProfileScreen
        token={token}
        coachUserId={view.coachUserId}
        onBack={() => setView({ screen: "list" })}
        onOpenListing={(listingId) => setView({ screen: "profile", listingId, coachUserId: view.coachUserId })}
      />
    );
  }

  if (view.screen === "resumeBooking") {
    return (
      <ResumeBooking
        token={token}
        listingId={view.listingId}
        onReady={(listing) => setView({ screen: "booking", listing, fromList: view.fromList })}
        onFailed={() =>
          setView(view.fromList ? { screen: "list" } : { screen: "profile", listingId: view.listingId, coachUserId: null })
        }
      />
    );
  }

  if (view.screen === "profile") {
    return (
      <ListingPublicProfileScreen
        token={token}
        listingId={view.listingId}
        onBack={() =>
          setView(view.coachUserId ? { screen: "coachProfile", coachUserId: view.coachUserId } : { screen: "list" })
        }
        ownUserId={myUserId}
        canFavorite={canFavorite}
        onFavoriteChange={(listingId, isFavorite) => setState((current) => current.status === "ready" ? {
          ...current,
          listings: current.listings
            .filter((item) => !(favoriteOnly && item.id === listingId && !isFavorite))
            .map((item) => item.id === listingId ? { ...item, isFavorite } : item),
        } : current)}
        onBook={(listing) => (guest ? onRequireLogin?.(listing.id) : setView({ screen: "booking", listing }))}
      />
    );
  }

  if (view.screen === "booking") {
    return (
      <BookingFlow
        token={token}
        listing={view.listing}
        onBack={() =>
          setView(
            view.fromList
              ? { screen: "list" }
              : { screen: "profile", listingId: view.listing.id, coachUserId: view.listing.coachUserId },
          )
        }
        onBooked={(booking) => setView({ screen: "confirmed", booking })}
      />
    );
  }

  if (view.screen === "confirmed") {
    return (
      <div className={teamStyles.screen}>
        <div className={teamStyles.teamCard}>
          <div className={styles.successIcon}>
            <Icon name="check-circle" size={40} />
          </div>
          <h2 className={teamStyles.teamName}>Заявка отправлена!</h2>
          <p className={teamStyles.teamMeta}>
            Заявка{view.booking.listingTitle ? ` на «${view.booking.listingTitle}»` : ""} на{" "}
            {new Date(view.booking.startsAt).toLocaleString("ru-RU", { day: "2-digit", month: "long", hour: "2-digit", minute: "2-digit", timeZone: "UTC" })}{" "}
            отправлена тренеру {view.booking.coachFullName}. Тренер должен подтвердить запись — вы получите уведомление, а
            статус всегда виден в «Мои брони».
          </p>
          <button type="button" className={teamStyles.addButton} onClick={() => navigateApp({ kind: "my-bookings" })}>
            Посмотреть заявку
          </button>
          <button
            type="button"
            className={profileStyles.buttonSecondary}
            style={{ marginTop: 8 }}
            onClick={() => setView({ screen: "list" })}
          >
            Вернуться к тренерам
          </button>
        </div>
      </div>
    );
  }

  const tabs = (
    <div className={matchStyles.tabs} role="group" aria-label="Раздел">
      <button type="button" className={view.screen === "match" ? matchStyles.tab : `${matchStyles.tab} ${matchStyles.tabOn}`} aria-pressed={view.screen !== "match"} onClick={() => setView({ screen: "list" })}>
        Каталог
      </button>
      <button type="button" className={view.screen === "match" ? `${matchStyles.tab} ${matchStyles.tabOn}` : matchStyles.tab} aria-pressed={view.screen === "match"} onClick={() => setView({ screen: "match" })}>
        Подобрать тренера
      </button>
    </div>
  );

  if (view.screen === "match") {
    return (
      <div className={teamStyles.screen}>
        {/* on desktop the page heading already shows the title */}
        <h1 className={isDesktop ? `${teamStyles.heading} ${teamStyles.headingDup}` : teamStyles.heading}>Тренеры</h1>
        {tabs}
        <MatchRequestScreen
          guest={guest}
          onRequireLogin={() => navigate(loginUrl("/?match=1"))}
          onOpenCoach={(coachUserId) => setView({ screen: "coachProfile", coachUserId })}
        />
      </div>
    );
  }

  return (
    <div className={teamStyles.screen}>
      {isDesktop ? (
        // the page heading already shows the title and the create button
        <h1 className={`${teamStyles.heading} ${teamStyles.headingDup}`}>Тренеры</h1>
      ) : (
        <div className={teamStyles.headerRow}>
          <h1 className={teamStyles.heading}>Тренеры</h1>
          {canCreateListing && (
            <button type="button" className={teamStyles.addButton} onClick={() => setView({ screen: "createListing" })}>
              <Icon name="plus" size={16} />
              Создать объявление
            </button>
          )}
        </div>
      )}

      {tabs}

      {canFavorite && (
        <button
          type="button"
          className={favoriteOnly ? `${styles.favoriteFilter} ${styles.favoriteFilterOn}` : styles.favoriteFilter}
          aria-pressed={favoriteOnly}
          onClick={() => {
            const next = !favoriteOnly;
            setFavoriteOnly(next);
            applyFilters({ favoriteOnly: next });
          }}
        >
          {favoriteOnly ? "♥ Только избранные" : "♡ Только избранные"}
        </button>
      )}
      {favoriteError && <p role="alert" className={styles.favoriteError}>{favoriteError}</p>}

      <div className={styles.marketplaceLayout}>
        <div className={styles.filterPanel}>
          <h2 className={styles.filterPanelTitle}>Фильтры</h2>
          <div className={styles.sportFilter}>
            <SportSelect managed required={false} placeholder="Все виды спорта" value={sport} onChange={(next) => {
              setSelectedSport(next);
              applyFilters({ sport: next });
            }} />
          </div>

          <div className={styles.filterField}>
            <span className={styles.filterFieldLabel}>Город</span>
            <input
              className={styles.filterFieldInput}
              placeholder="Например, Москва"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              onBlur={() => applyFilters()}
            />
          </div>

          <div className={`${styles.filterField} ${styles.filterFieldPrice}`}>
            <span className={styles.filterFieldLabel}>Цена, ₽</span>
            <div className={styles.priceInputRow}>
              <input
                className={styles.filterFieldInput}
                type="number"
                inputMode="numeric"
                min={0}
                placeholder="От"
                aria-label="Минимальная цена"
                value={minPriceText}
                onChange={(e) => setMinPriceText(e.target.value)}
                onBlur={() => applyFilters()}
                onKeyDown={(e) => e.key === "Enter" && applyFilters()}
              />
              <span className={styles.priceDash}>—</span>
              <input
                className={styles.filterFieldInput}
                type="number"
                inputMode="numeric"
                min={0}
                placeholder="До"
                aria-label="Максимальная цена"
                value={maxPriceText}
                onChange={(e) => setMaxPriceText(e.target.value)}
                onBlur={() => applyFilters()}
                onKeyDown={(e) => e.key === "Enter" && applyFilters()}
              />
            </div>
            <input
              className={styles.priceSlider}
              type="range"
              min={0}
              max={MAX_PRICE_CEILING}
              step={100}
              value={Math.min(parsePrice(maxPriceText) ?? MAX_PRICE_CEILING, MAX_PRICE_CEILING)}
              onChange={(e) => {
                const value = Number(e.target.value);
                setMaxPriceText(value >= MAX_PRICE_CEILING ? "" : String(value));
              }}
              onMouseUp={() => applyFilters()}
              onTouchEnd={() => applyFilters()}
              onKeyUp={() => applyFilters()}
            />
          </div>

          <div className={`${styles.filterField} ${styles.filterFieldRating}`}>
            <span className={styles.filterFieldLabel}>Рейтинг</span>
            <div className={styles.ratingPillRow}>
              {[undefined, 4.5, 4.8].map((r) => (
                <button
                  key={r ?? "any"}
                  type="button"
                  className={minRating === r ? styles.ratingPillActive : styles.ratingPill}
                  onClick={() => {
                    setMinRating(r);
                    applyFilters({ minRating: r });
                  }}
                >
                  {r ? `${r}+` : "Любой"}
                </button>
              ))}
            </div>
          </div>

          <div className={styles.filterActions}>
            <div className={styles.onlineToggleRow}>
              <span className={styles.onlineToggleLabel}>Онлайн-занятия</span>
              <button
                type="button"
                className={onlineOnly ? `${styles.switch} ${styles.switchOn}` : styles.switch}
                onClick={() => {
                  const next = !onlineOnly;
                  setOnlineOnly(next);
                  applyFilters({ onlineOnly: next });
                }}
              >
                <span className={styles.switchKnob} />
              </button>
            </div>

            <button type="button" className={styles.resetFiltersLink} onClick={resetFilters}>
              Сбросить фильтры
            </button>
          </div>
        </div>

        <div className={styles.resultsColumn}>
          {state.status === "ready" && (
            <div className={styles.resultsHeader}>
              <span>Найдено {count(state.listings.length, "объявление", "объявления", "объявлений")}</span>
              <div className={styles.layoutToggleRow}>
                <button
                  type="button"
                  className={listingsLayout === "column" ? styles.layoutToggleButtonActive : styles.layoutToggleButton}
                  title="В колонну"
                  aria-label="В колонну"
                  aria-pressed={listingsLayout === "column"}
                  onClick={() => setLayout("column")}
                >
                  <Icon name="list" size={16} />
                </button>
                <button
                  type="button"
                  className={listingsLayout === "grid3" ? styles.layoutToggleButtonActive : styles.layoutToggleButton}
                  title="3 в ряд"
                  aria-label="3 в ряд"
                  aria-pressed={listingsLayout === "grid3"}
                  onClick={() => setLayout("grid3")}
                >
                  <Icon name="grid-3" size={16} />
                </button>
              </div>
            </div>
          )}

          {state.status === "loading" && <StateScreen kind="loading" title="Загрузка тренеров…" />}
          {state.status === "error" && (
            <StateScreen kind="error" title="Не удалось загрузить тренеров" description={state.message} onRetry={() => applyFilters()} />
          )}
          {state.status === "ready" && state.listings.length === 0 && (
            <StateScreen kind="empty" title={favoriteOnly ? "В избранном пока пусто" : "Пока никого нет"} description={favoriteOnly ? "Сохраните понравившееся объявление, и оно появится здесь." : "Объявления появятся здесь, когда тренеры их опубликуют."} />
          )}
          {state.status === "ready" && state.listings.length > 0 && (() => {
            const selected = state.listings.find((l) => l.id === selectedId) ?? state.listings[0]!;
            const gridClassName = listingsLayout === "grid3" ? styles.listingsGrid3 : styles.listingsColumn;
            const cards = (
              <div className={gridClassName}>
                {state.listings.map((listing) => (
                  <ListingCardView
                    key={listing.id}
                    token={token}
                    listing={listing}
                    own={!!myUserId && listing.coachUserId === myUserId}
                    onFavorite={canFavorite && listing.coachUserId !== myUserId ? () => void toggleFavorite(listing) : undefined}
                    favoritePending={favoritePendingId === listing.id}
                    onBook={
                      showDetailPanel
                        ? undefined
                        : () => (guest ? onRequireLogin?.(listing.id) : setView({ screen: "resumeBooking", listingId: listing.id, fromList: true }))
                    }
                    onOpen={() => openListing(listing, showDetailPanel
                      ? undefined
                      : { screen: "coachProfile", coachUserId: listing.coachUserId })}
                  />
                ))}
              </div>
            );

            // libraryLayout reserves a fixed 360px column for the detail
            // panel — only wrap in it when that panel actually renders, or
            // the reserved (empty) column starves the cards of width.
            if (!showDetailPanel) return cards;

            return (
              <div className={libStyles.libraryLayout}>
                <div className={libStyles.libraryMain}>{cards}</div>
                <ListingDetailPanel
                  token={token}
                  listing={selected}
                  own={!!myUserId && selected.coachUserId === myUserId}
                  onBook={() => setView({ screen: "profile", listingId: selected.id, coachUserId: selected.coachUserId })}
                  onOpenProfile={() => setView({ screen: "coachProfile", coachUserId: selected.coachUserId })}
                />
              </div>
            );
          })()}
        </div>
      </div>
    </div>
  );
}
