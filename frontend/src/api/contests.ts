import { apiRequest } from "./client";
export interface Prize {
  place: number;
  title: string;
  description: string;
}
export interface Award {
  delivered_at: string | null;
  received_at: string | null;
  public_note: string;
}
export interface ContestRow {
  place: number;
  name: string;
  training_count: number;
  active_days: number;
  is_me: boolean;
  award: Award | null;
  user_id?: string;
}
export interface ContestSummary {
  id: string;
  title: string;
  start_date: string;
  end_date: string;
  finalized_at: string | null;
  month?: string;
  published?: boolean;
}
export interface Contest extends ContestSummary {
  month: string;
  theme: "winter" | "energy" | "classic";
  banner_url: string | null;
  review_until: string;
  phase: "upcoming" | "active" | "review" | "finalized" | "draft";
  published: boolean;
  rules_version: string;
  prizes: Prize[];
  leaderboard: ContestRow[];
  participant_count: number;
  my_result: {
    place: number | null;
    training_count: number;
    active_days: number;
  } | null;
  my_award: Award | null;
  can_join: boolean;
  can_finalize: boolean;
}
export interface ContestMessage {
  id: number;
  from_admin: boolean;
  body: string;
  created_at: string;
}
export const contestRequest = <T>(
  path: string,
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE" = "GET",
  body?: unknown,
) => apiRequest<T>(path, { method, body, silent: true });
export const currentContest = () =>
  contestRequest<Contest | null>("/api/contests/current");
export const getContest = (id: string) =>
  contestRequest<Contest>(`/api/contests/${id}`);
export const contestDate = (date: string) =>
  new Date(date.slice(0, 10) + "T12:00:00Z").toLocaleDateString("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Europe/Moscow",
  });
export const lastDay = (end: string) =>
  new Date(Date.parse(end + "T00:00:00Z") - 86400000)
    .toISOString()
    .slice(0, 10);
export const PHASES = {
  upcoming: "Скоро старт",
  active: "Конкурс идёт",
  review: "Проверяем результаты",
  finalized: "Итоги опубликованы",
  draft: "Черновик",
};

export type ContestBannerData = Pick<
  Contest,
  "id" | "title" | "theme" | "banner_url" | "start_date" | "end_date" | "phase"
>;
export const currentContestPreview = () =>
  contestRequest<ContestBannerData | null>(
    "/api/contests/current?preview=true",
  );
