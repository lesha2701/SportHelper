import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { FirstStepsCard } from "./FirstStepsCard";
import { completeOnboarding } from "../../api/users";
import { getCalendar } from "../../api/calendar";
import { listMyListings } from "../../api/coachListings";

const { auth, updateUser } = vi.hoisted(() => ({
  auth: { state: { status: "ready", user: { completedOnboardingVersion: 0, currentOnboardingVersion: 1, vkLinked: false, telegramLinked: false } } },
  updateUser: vi.fn(),
}));
vi.mock("../../context/AuthContext", () => ({ useAuth: () => ({ state: auth.state, updateUser }) }));
vi.mock("../../api/users", () => ({ completeOnboarding: vi.fn() }));
vi.mock("../../api/calendar", () => ({ getCalendar: vi.fn() }));
vi.mock("../../api/coachListings", () => ({ listMyListings: vi.fn() }));
const actions = { onOpenProfile: vi.fn(), onOpenSettings: vi.fn(), onMarketplaceAction: vi.fn(), onCreateTraining: vi.fn() };
beforeEach(() => {
  vi.clearAllMocks();
  auth.state.user = { completedOnboardingVersion: 0, currentOnboardingVersion: 1, vkLinked: false, telegramLinked: false };
  vi.mocked(getCalendar).mockResolvedValue([]);
  vi.mocked(listMyListings).mockResolvedValue([]);
});
afterEach(cleanup);

it("shows athlete actions in the app, tracks actual completion and supports folding", async () => {
  render(<FirstStepsCard token="t" role="player" hasProfile {...actions} />);
  await waitFor(() => expect(getCalendar).toHaveBeenCalled());
  expect(screen.getByText("Ваш старт · 1 из 3")).toBeTruthy();
  expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /Найти тренера/ }));
  expect(actions.onMarketplaceAction).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Создать личную тренировку" }));
  expect(actions.onCreateTraining).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Открыть профиль" }));
  expect(actions.onOpenProfile).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Настроить уведомления" }));
  expect(actions.onOpenSettings).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Свернуть" }));
  expect(screen.queryByRole("button", { name: "Открыть профиль" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Развернуть" }));
  expect(screen.getByRole("button", { name: "Открыть профиль" })).toBeTruthy();
});
it("coach steps use listings and notification connection instead of athlete actions", async () => {
  auth.state.user.vkLinked = true;
  vi.mocked(listMyListings).mockResolvedValue([{}] as Awaited<ReturnType<typeof listMyListings>>);
  render(<FirstStepsCard token="t" role="coach" hasProfile {...actions} />);
  await screen.findByText("Ваш старт · 3 из 3");
  expect(getCalendar).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Создать личную тренировку" })).toBeNull();
  vi.mocked(completeOnboarding).mockResolvedValue({ completedOnboardingVersion: 1 } as Awaited<ReturnType<typeof completeOnboarding>>);
  fireEvent.click(screen.getByRole("button", { name: "Завершить знакомство" }));
  await waitFor(() => expect(updateUser).toHaveBeenCalledWith({ completedOnboardingVersion: 1 }));
});
it("does not fetch or show for people who have already finished", () => {
  auth.state.user.completedOnboardingVersion = 1;
  render(<FirstStepsCard token="t" role="player" hasProfile {...actions} />);
  expect(screen.queryByRole("region")).toBeNull();
  expect(getCalendar).not.toHaveBeenCalled();
});
it("does not claim an unknown activity is complete and allows retry on failed loading", async () => {
  vi.mocked(getCalendar).mockRejectedValueOnce(new Error("offline"));
  render(<FirstStepsCard token="t" role="player" hasProfile={false} {...actions} />);
  fireEvent.click(await screen.findByRole("button", { name: "Повторить" }));
  await waitFor(() => expect(getCalendar).toHaveBeenCalledTimes(2));
  expect(screen.getByText("Ваш старт · 0 из 3")).toBeTruthy();
});
it("keeps guidance visible when saving dismissal fails", async () => {
  vi.mocked(completeOnboarding).mockRejectedValueOnce(new Error("offline"));
  render(<FirstStepsCard token="t" role="player" hasProfile {...actions} />);
  fireEvent.click(screen.getByRole("button", { name: "Больше не показывать" }));
  await act(async () => {});
  expect(screen.getByRole("alert").textContent).toContain("Не удалось сохранить");
  expect(updateUser).not.toHaveBeenCalled();
});
