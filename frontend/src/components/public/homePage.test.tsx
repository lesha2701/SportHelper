import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { HomePage } from "./HomePage";

vi.mock("../../api/coachListings", () => ({ listListings: vi.fn(async () => []) }));
vi.mock("./PublicShell", () => ({ PublicShell: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
afterEach(cleanup);

it("offers a public demonstration that makes no booking or registration request", async () => {
  render(<HomePage />);
  expect(screen.getByText(/демонстрационные данные/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Я тренер" }));
  fireEvent.click(screen.getByRole("button", { name: "План и задания" }));
  expect(screen.getByText(/назначьте домашнее задание из шаблона/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Попробовать отправить отчёт" }));
  expect(screen.getByRole("button", { name: /Отчёт отправлен · пример/ })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Прогресс" }));
  expect(screen.getByRole("img", { name: /Демонстрационный результат/ })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Календарь" }));
  fireEvent.click(screen.getByRole("button", { name: "Показать пример на Пн" }));
  expect(screen.getByText("День для восстановления")).toBeTruthy();
});
it("has readable FAQ with policy links and a coach-specific registration entry", () => {
  render(<HomePage />);
  const question = screen.getByText("Как вы проверяете тренеров?");
  fireEvent.click(question);
  expect(question.closest("details")?.open).toBe(true);
  expect(screen.getByRole("link", { name: "правилами отмены и переноса" }).getAttribute("href")).toBe("/service-terms");
  expect(screen.getByRole("link", { name: /Стать тренером на платформе/ }).getAttribute("href")).toBe("/register?role=coach");
  expect(screen.getByRole("heading", { name: "Ближе к своей спортивной цели" })).toBeTruthy();
});
