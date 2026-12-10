import { useEffect, useState } from "react";
import {
  currentContestPreview,
  contestDate,
  lastDay,
  PHASES,
  type ContestBannerData,
} from "../../api/contests";
import { Link } from "../Link";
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
          <path
            d="M211 30 157 105h28l-45 65h40l-30 47h124l-31-47h39l-45-65h28Z"
            fill="#ff3038"
          />
          <path
            d="m212 13 4 10 11 1-8 7 2 11-9-6-10 6 2-11-8-7 11-1Z"
            fill="currentColor"
          />
          <path
            d="m180 107 49 18m-62 39 85 21"
            stroke="currentColor"
            strokeWidth="3"
            opacity=".7"
          />
          <path d="M206 216v19" stroke="currentColor" strokeWidth="10" />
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
export function ContestBanner({ contest }: { contest: ContestBannerData }) {
  return (
    <Link
      to={`/contests/${contest.id}`}
      className={`${styles.banner} ${styles[contest.theme]}`}
    >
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
        <span className={styles.bannerButton}>
          Рейтинг и призы <span aria-hidden="true">↗</span>
        </span>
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
    </Link>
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
  return contest ? <ContestBanner contest={contest} /> : null;
}
