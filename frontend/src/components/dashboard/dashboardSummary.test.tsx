import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getCalendar } from "../../api/calendar";
import { getPlayerStats } from "../../api/stats";
import type { PlayerStats } from "../../types/stats";
import { PlayerDashboard } from "./PlayerDashboard";

vi.mock("../../api/calendar", () => ({ getCalendar: vi.fn() }));
vi.mock("../../api/stats", () => ({ getPlayerStats: vi.fn() }));
vi.mock("../blog/FeaturedPost", () => ({ FeaturedPost: () => <section aria-label="Статья дня">Статья дня</section> }));

beforeEach(() => {
  window.matchMedia = ((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia;
  vi.mocked(getCalendar).mockResolvedValue([]);
  vi.mocked(getPlayerStats).mockResolvedValue({
    personalTrainingsCount: 3, metrics: [], matchesHistory: [],
    personalOverview: { completedCount: 3, totalMinutes: 195, activeDaysThisMonth: 2, weeklyStreak: 2 },
  } as unknown as PlayerStats);
});
afterEach(cleanup);

it("shows the daily article after the week and a short personal summary with a details action", async () => {
  const onOpenMyStats = vi.fn();
  const { container } = render(<PlayerDashboard token="t" userId="me" onOpenEvent={() => {}} onCreateTraining={() => {}} onFindCoach={() => {}} onOpenMyStats={onOpenMyStats} />);
  expect(await screen.findByText("3 ч 15 мин")).toBeTruthy();
  expect(screen.getByText("Личных тренировок проведено")).toBeTruthy();
  expect(screen.getByText("Недель подряд с тренировкой")).toBeTruthy();
  const html = container.innerHTML;
  expect(html.indexOf("Эта неделя")).toBeLessThan(html.indexOf("Статья дня"));
  expect(html.indexOf("Статья дня")).toBeLessThan(html.indexOf("В цифрах"));
  fireEvent.click(screen.getByRole("button", { name: /Подробнее/ }));
  expect(onOpenMyStats).toHaveBeenCalledOnce();
});
