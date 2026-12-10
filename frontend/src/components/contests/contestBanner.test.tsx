import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { CollapsibleContestBanner } from "./ContestBanner";
import type { ContestBannerData } from "../../api/contests";
const contest: ContestBannerData = {
  id: "11111111-1111-4111-8111-111111111111",
  title: "Новогодний вызов",
  phase: "upcoming",
  theme: "winter",
  banner_url: null,
  start_date: "2026-12-11",
  end_date: "2027-01-01",
};
const key = `sportarena:contest-banner:${contest.id}`;
beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  localStorage.clear();
});
it("collapses to a short linked title and keeps the toggle outside the navigation link", () => {
  render(<CollapsibleContestBanner contest={contest} />);
  const button = screen.getByRole("button", {
    name: "Свернуть баннер конкурса",
  });
  expect(button.getAttribute("aria-expanded")).toBe("true");
  expect(button.closest("a")).toBeNull();
  fireEvent.click(button);
  const expand = screen.getByRole("button", {
    name: "Развернуть баннер конкурса",
  });
  expect(expand.getAttribute("aria-expanded")).toBe("false");
  expect(
    document.getElementById(expand.getAttribute("aria-controls")!)?.hidden,
  ).toBe(true);
  expect(screen.queryByRole("heading", { name: contest.title })).toBeNull();
  expect(
    screen.getByRole("link", { name: /Новогодний вызов/ }).getAttribute("href"),
  ).toBe(`/contests/${contest.id}`);
  expect(localStorage.getItem(key)).toBe("collapsed");
  fireEvent.click(expand);
  expect(screen.getByRole("heading", { name: contest.title })).toBeTruthy();
  expect(localStorage.getItem(key)).toBeNull();
});
it("remembers collapse on remount but opens a new contest in full", () => {
  const view = render(<CollapsibleContestBanner contest={contest} />);
  fireEvent.click(
    screen.getByRole("button", { name: "Свернуть баннер конкурса" }),
  );
  view.unmount();
  const again = render(<CollapsibleContestBanner contest={contest} />);
  expect(
    screen.getByRole("button", { name: "Развернуть баннер конкурса" }),
  ).toBeTruthy();
  again.unmount();
  render(
    <CollapsibleContestBanner
      contest={{
        ...contest,
        id: "22222222-2222-4222-8222-222222222222",
        title: "Январский вызов",
      }}
    />,
  );
  expect(
    screen.getByRole("button", { name: "Свернуть баннер конкурса" }),
  ).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Январский вызов" })).toBeTruthy();
});
it("still collapses and expands when browser storage is blocked", () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  render(<CollapsibleContestBanner contest={contest} />);
  fireEvent.click(
    screen.getByRole("button", { name: "Свернуть баннер конкурса" }),
  );
  expect(screen.getByRole("link", { name: /Новогодний вызов/ })).toBeTruthy();
  fireEvent.click(
    screen.getByRole("button", { name: "Развернуть баннер конкурса" }),
  );
  expect(screen.getByRole("heading", { name: contest.title })).toBeTruthy();
});
