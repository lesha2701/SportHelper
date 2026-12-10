import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { currentContestPreview } from "../../api/contests";
import { listCoachPendingBookings } from "../../api/bookings";
import { getCalendar } from "../../api/calendar";
import { listMyListings } from "../../api/coachListings";
import { listMyTeams } from "../../api/teams";
import type { CalendarEvent } from "../../types/calendar";
import { CoachDashboard } from "./CoachDashboard";

vi.mock("../../api/contests", async (importOriginal) => ({
  ...await importOriginal<typeof import("../../api/contests")>(),
  currentContestPreview: vi.fn(),
}));
vi.mock("../../api/teams", () => ({ listMyTeams: vi.fn() }));
vi.mock("../../api/calendar", () => ({ getCalendar: vi.fn() }));
vi.mock("../../api/coachListings", () => ({ listMyListings: vi.fn() }));
vi.mock("../../api/bookings", () => ({ listCoachPendingBookings: vi.fn() }));
vi.mock("../../api/stats", () => ({ getTeamStats: vi.fn() }));
vi.mock("../../api/matches", () => ({ listTeamMatches: vi.fn() }));

beforeEach(() => {
  window.matchMedia = ((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia;
  vi.mocked(currentContestPreview).mockResolvedValue(null);
  vi.mocked(listMyListings).mockResolvedValue([]);
});
afterEach(cleanup);

const inDays = (days: number) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const event = (id: string, date: string): CalendarEvent =>
  ({ id, type: "training", title: `Занятие ${id}`, date, time: "23:00:00", teamName: null, status: "scheduled" }) as unknown as CalendarEvent;

describe("a coach who is not in a team", () => {
  it("sees the nearest event, the week and their numbers instead of an empty screen", async () => {
    vi.mocked(listMyTeams).mockResolvedValue([]);
    vi.mocked(getCalendar).mockResolvedValue([event("a", inDays(1)), event("b", inDays(10))]);
    vi.mocked(listCoachPendingBookings).mockResolvedValue([{}, {}, {}] as never);
    render(<CoachDashboard token="t" onOpenEvent={() => {}} onOpenTeam={() => {}} onCreateTraining={() => {}} onCreateListing={() => {}} />);

    expect((await screen.findAllByText("Занятие a")).length).toBeGreaterThan(0); // the nearest event (and the week grid)
    expect(screen.getByText("Ближайшее событие")).toBeTruthy();
    expect(screen.getByText("Эта неделя")).toBeTruthy();
    expect(screen.getByText("Событий в ближайшие 2 недели")).toBeTruthy();
    expect((await screen.findAllByText("3")).length).toBeGreaterThan(0); // new requests
    expect(screen.queryByRole("button", { name: "Создать команду" })).toBeNull();
    expect(screen.queryByText("Пока нет команд")).toBeNull();
  });

  it("still shows the rest when the requests cannot be loaded", async () => {
    vi.mocked(listMyTeams).mockResolvedValue([]);
    vi.mocked(getCalendar).mockResolvedValue([]);
    vi.mocked(listCoachPendingBookings).mockRejectedValue(new Error("offline"));
    render(<CoachDashboard token="t" onOpenEvent={() => {}} onOpenTeam={() => {}} onCreateTraining={() => {}} onCreateListing={() => {}} />);

    expect(await screen.findByText("Нет ближайших событий")).toBeTruthy();
    expect(screen.getByText("Новых заявок")).toBeTruthy();
  });

  it("offers the first listing only when the coach has none", async () => {
    vi.mocked(getCalendar).mockResolvedValue([]);
    vi.mocked(listCoachPendingBookings).mockResolvedValue([]);
    const onCreateListing = vi.fn();
    const view = render(<CoachDashboard token="t" onOpenEvent={() => {}} onOpenTeam={() => {}} onCreateTraining={() => {}} onCreateListing={onCreateListing} />);
    fireEvent.click(await screen.findByRole("button", { name: "Создать объявление" }));
    expect(onCreateListing).toHaveBeenCalledOnce();

    view.unmount();
    vi.mocked(listMyListings).mockResolvedValue([{}] as never);
    render(<CoachDashboard token="t" onOpenEvent={() => {}} onOpenTeam={() => {}} onCreateTraining={() => {}} onCreateListing={onCreateListing} />);
    expect(await screen.findByText("Нет ближайших событий")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Создать объявление" })).toBeNull();
  });
});


it("shows the published contest to a marketplace coach even before its start", async () => {
  vi.mocked(currentContestPreview).mockResolvedValue({
    id: "11111111-1111-4111-8111-111111111111", title: "Новогодний вызов", theme: "winter",
    banner_url: null, start_date: "2026-12-11", end_date: "2027-01-01", phase: "upcoming",
  });
  vi.mocked(listMyTeams).mockResolvedValue([]);
  vi.mocked(getCalendar).mockResolvedValue([]);
  vi.mocked(listCoachPendingBookings).mockResolvedValue([]);
  render(<CoachDashboard token="t" onOpenEvent={() => {}} onOpenTeam={() => {}} onCreateTraining={() => {}} onCreateListing={() => {}} />);
  const banner = await screen.findByRole("link", { name: /Новогодний вызов/ });
  expect(banner.getAttribute("href")).toBe("/contests/11111111-1111-4111-8111-111111111111");
  expect(screen.getAllByRole("link", { name: /Новогодний вызов/ })).toHaveLength(1);
  expect(screen.getByText(/Скоро старт/)).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Эта неделя" })).toBeTruthy();
});
