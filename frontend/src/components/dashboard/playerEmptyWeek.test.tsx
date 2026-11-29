import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getCalendar } from "../../api/calendar";
import { getPlayerStats } from "../../api/stats";
import type { CalendarEvent } from "../../types/calendar";
import type { PlayerStats } from "../../types/stats";
import { PlayerDashboard } from "./PlayerDashboard";

vi.mock("../../api/calendar", () => ({ getCalendar: vi.fn() }));
vi.mock("../../api/stats", () => ({ getPlayerStats: vi.fn() }));
vi.mock("../../api/ai", () => ({ getProgressAnalysis: vi.fn() }));
vi.mock("../blog/FeaturedPost", () => ({ FeaturedPost: () => null }));

const today = () => {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
};

beforeEach(() => {
  window.matchMedia = ((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia;
  vi.mocked(getPlayerStats).mockResolvedValue({
    personalTrainingsCount: 0, metrics: [], matchesHistory: [],
    personalOverview: { completedCount: 0, totalMinutes: 0, activeDaysThisMonth: 0, weeklyStreak: 0 },
  } as unknown as PlayerStats);
});
afterEach(cleanup);

describe("player dashboard empty week", () => {
  it("offers both ways to schedule a training", async () => {
    vi.mocked(getCalendar).mockResolvedValue([]);
    const onCreateTraining = vi.fn();
    const onFindCoach = vi.fn();
    render(<PlayerDashboard token="t" userId="me" onOpenEvent={() => {}} onCreateTraining={onCreateTraining} onFindCoach={onFindCoach} onOpenMyStats={() => {}} />);

    fireEvent.click(await screen.findByRole("button", { name: "Создать личную тренировку" }));
    fireEvent.click(screen.getByRole("button", { name: "Найти тренера" }));
    expect(onCreateTraining).toHaveBeenCalledOnce();
    expect(onFindCoach).toHaveBeenCalledOnce();
  });

  it("hides the prompt when a training is scheduled this week", async () => {
    vi.mocked(getCalendar).mockResolvedValue([{
      id: "training-1", type: "training", date: today(), time: "23:00:00",
      title: "Личная тренировка", teamId: null, teamName: null, status: "scheduled",
    } satisfies CalendarEvent]);
    render(<PlayerDashboard token="t" userId="me" onOpenEvent={() => {}} onCreateTraining={() => {}} onFindCoach={() => {}} onOpenMyStats={() => {}} />);

    expect((await screen.findAllByText("Личная тренировка")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Найти тренера" })).toBeNull();
  });
});
