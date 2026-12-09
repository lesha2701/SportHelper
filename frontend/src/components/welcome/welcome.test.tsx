import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WelcomeGuide, WELCOME_STEP_COUNT } from "./WelcomeGuide";

afterEach(cleanup);
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

describe("short optional help by role", () => {
  it("shows only three relevant screens for an athlete", () => {
    const finish = vi.fn();
    render(<WelcomeGuide manual roles={{ player: true, coach: false }} onFinish={finish} />);
    expect(WELCOME_STEP_COUNT).toBe(3);
    expect(screen.getByText("Ваш старт в SportArenaGlobal")).toBeTruthy();
    expect(screen.queryByText(/Создайте объявление/)).toBeNull();
    click("Далее");
    expect(screen.getByText("Ваш план и прогресс")).toBeTruthy();
    click("Далее");
    expect(screen.getByText("Не пропускайте важное")).toBeTruthy();
    expect(screen.queryByText(/переключаться|совмещать обе роли/i)).toBeNull();
    click("Готово");
    expect(finish).toHaveBeenCalledWith("completed");
  });
  it("explains announcements and library homework to a coach, without team features", () => {
    render(<WelcomeGuide manual roles={{ player: false, coach: true }} onFinish={vi.fn()} />);
    expect(screen.getByText(/Создайте объявление/)).toBeTruthy();
    click("Далее");
    expect(screen.getByText(/домашнее задание из шаблона/)).toBeTruthy();
    expect(screen.queryByText(/команд/)).toBeNull();
    click("Назад");
    expect(screen.getByText("Ваш старт в SportArenaGlobal")).toBeTruthy();
  });
  it("can be closed immediately with the button or Escape", () => {
    const finish = vi.fn();
    render(<WelcomeGuide manual onFinish={finish} />);
    click("Закрыть");
    expect(finish).toHaveBeenCalledWith("completed");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(finish).toHaveBeenCalledTimes(2);
  });
});
