import { useEffect, useId, useState } from "react";
import {
  currentContestPreview,
  contestDate,
  lastDay,
  PHASES,
  type ContestBannerData,
} from "../../api/contests";
import { Link } from "../Link";
import { Icon } from "../shared/Icon";
import styles from "./contests.module.css";

export function ContestArt({ winter = false }: { winter?: boolean }) {
  return (
    <svg className={styles.art} viewBox="0 0 360 260" aria-hidden="true">
      <circle
        cx="208"
        cy="140"
        r="100"
        fill="none"
        stroke="currentColor"
        strokeWidth="1"
        opacity=".2"
      />
      <circle
        cx="208"
        cy="140"
        r="72"
        fill="none"
        stroke="currentColor"
        strokeDasharray="4 8"
        opacity=".25"
      />
      {winter ? (
        <>
          <path d="M205 199h14v34h-14z" fill="#d5b9a1" />
          <path
            d="M212 43C203 65 187 86 166 105L187 104C172 127 154 148 140 158L168 155C155 176 139 194 125 202Q212 224 299 202C285 194 269 176 256 155L284 158C270 148 252 127 237 104L258 105C237 86 221 65 212 43Z"
            fill="#ff3038"
          />
          <path
            d="m212 19 5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1Z"
            fill="#fff0d6"
          />
          <g
            fill="none"
            stroke="#fff0d6"
            strokeWidth="2.5"
            strokeLinecap="round"
          >
            <path d="M184 97Q211 114 240 97" />
            <path d="M161 145Q211 173 263 145" />
            <path d="M145 189Q211 215 279 189" />
          </g>
          <g fill="#fff0d6">
            <circle cx="201" cy="92" r="3.5" />
            <circle cx="229" cy="130" r="4" />
            <circle cx="189" cy="145" r="4" />
            <circle cx="183" cy="186" r="4.5" />
            <circle cx="241" cy="185" r="4.5" />
          </g>
          {[45, 84, 120, 294, 321].map((x, i) => (
            <path
              key={x}
              d={`M${x} ${40 + i * 32}v12m-6-6h12`}
              stroke="currentColor"
              opacity=".5"
            />
          ))}
        </>
      ) : (
        <>
          <circle cx="208" cy="140" r="66" fill="#ff3038" />
          <path
            d="M143 140h130m-65-65v130m-46-113c59 35 59 71 0 106m92-106c-59 35-59 71 0 106"
            stroke="#111113"
            strokeWidth="3"
            fill="none"
          />
        </>
      )}
      <path
        d="M63 202h61v43H63zM92 191v54M56 202h75"
        fill="#fff"
        fillOpacity=".08"
        stroke="currentColor"
        strokeWidth="2"
      />
      <path
        d="M92 201c-28-3-18-25-6-12l6 12c28-3 18-25 6-12Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      />
    </svg>
  );
}
export function ContestBanner({
  contest,
  linked = true,
}: {
  contest: ContestBannerData;
  linked?: boolean;
}) {
  const content = (
    <>
      <div className={styles.bannerCopy}>
        <span className={styles.eyebrow}>
          Ежемесячный вызов · {PHASES[contest.phase]}
        </span>
        <h2>{contest.title}</h2>
        <p>
          {contest.phase === "review"
            ? "Проверяем занятия и готовим награждение. Смотрите предварительный рейтинг."
            : contest.phase === "finalized"
              ? "Поздравляем победителей! Посмотрите итоги и вручение призов."
              : "Тренируйтесь с тренером. Поднимайтесь в рейтинге. Три места — три приза."}
        </p>
        <span className={styles.bannerMeta}>
          {contestDate(contest.start_date)} —{" "}
          {contestDate(lastDay(contest.end_date))}
        </span>
        {linked && (
          <span className={styles.bannerButton}>
            Рейтинг и призы <span aria-hidden="true">↗</span>
          </span>
        )}
      </div>
      {contest.banner_url ? (
        <img
          className={styles.bannerImage}
          src={contest.banner_url}
          alt=""
          referrerPolicy="no-referrer"
        />
      ) : (
        <ContestArt winter={contest.theme === "winter"} />
      )}
    </>
  );
  const className = `${styles.banner} ${styles[contest.theme]}`;
  return linked ? (
    <Link to={`/contests/${contest.id}`} className={className}>
      {content}
    </Link>
  ) : (
    <section className={className} aria-label={contest.title}>
      {content}
    </section>
  );
}
/** Each new contest starts expanded; only this browser's presentation choice is stored. */
export function CollapsibleContestBanner({
  contest,
}: {
  contest: ContestBannerData;
}) {
  const storageKey = `sportarena:contest-banner:${contest.id}`;
  const contentId = useId();
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(storageKey) === "collapsed";
    } catch {
      return false;
    }
  });
  function toggle() {
    const next = !collapsed;
    setCollapsed(next);
    try {
      if (next) window.localStorage.setItem(storageKey, "collapsed");
      else window.localStorage.removeItem(storageKey);
    } catch {
      /* The control still works when browser storage is unavailable. */
    }
  }
  return (
    <section
      className={`${styles.promoFrame} ${collapsed ? styles.promoCollapsed : ""}`}
      aria-label={`Конкурс: ${contest.title}`}
    >
      {collapsed && (
        <Link to={`/contests/${contest.id}`} className={styles.compactContest}>
          <span className={styles.compactIcon}>
            <Icon name="trophy" size={22} />
          </span>
          <span className={styles.compactCopy}>
            <strong title={contest.title}>{contest.title}</strong>
            <span>{PHASES[contest.phase]} · Рейтинг и призы ↗</span>
          </span>
        </Link>
      )}
      <div id={contentId} hidden={collapsed}>
        <ContestBanner contest={contest} />
      </div>
      <button
        type="button"
        className={styles.promoToggle}
        onClick={toggle}
        aria-expanded={!collapsed}
        aria-controls={contentId}
        aria-label={
          collapsed ? "Развернуть баннер конкурса" : "Свернуть баннер конкурса"
        }
      >
        {collapsed ? "Развернуть" : "Свернуть"}
        <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true">
          <path
            d={collapsed ? "m4 6 4 4 4-4" : "m4 10 4-4 4 4"}
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>
    </section>
  );
}

export function CurrentContestBanner() {
  const [contest, setContest] = useState<ContestBannerData | null>(null);
  useEffect(() => {
    let active = true;
    currentContestPreview()
      .then((c) => {
        if (active) setContest(c);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return contest ? (
    <CollapsibleContestBanner key={contest.id} contest={contest} />
  ) : null;
}
