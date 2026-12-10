import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CoachProfileForm } from "./CoachProfileForm";
import { PlayerProfileForm } from "./PlayerProfileForm";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({ state: { status: "ready", user: { firstName: "Алиса", lastName: "Иванова" } } }),
}));
vi.mock("../../api/sports", () => ({ listSports: vi.fn(async () => ["Теннис"]) }));
afterEach(cleanup);

for (const [role, Form] of [["player", PlayerProfileForm], ["coach", CoachProfileForm]] as const) {
  describe(`${role} profile defaults`, () => {
    it("prefills the registered name, lets the person edit it, and submits the edit", async () => {
      const save = vi.fn(async () => {});
      render(<Form initial={null} onSubmit={save} />);
      const name = screen.getByRole("textbox", { name: /Имя/ });
      expect((name as HTMLInputElement).value).toBe("Алиса Иванова");
      await screen.findByRole("option", { name: "Теннис" });
      fireEvent.change(name, { target: { value: "Алиса Петрова" } });
      fireEvent.change(screen.getByRole("combobox", { name: /Вид спорта/ }), { target: { value: "Теннис" } });
      fireEvent.click(screen.getByRole("button", { name: /^Далее:/ }));
      fireEvent.click(screen.getByRole("button", { name: /^Далее:/ }));
      fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
      await waitFor(() => expect(save).toHaveBeenCalledWith(expect.objectContaining({ full_name: "Алиса Петрова", sport: "Теннис" })));
    });
  });
}

it("keeps an existing player's profile name instead of replacing it with the account name", () => {
  render(<PlayerProfileForm initial={{ userId: "u", fullName: "Спортивное имя", sport: "Теннис", age: null, heightCm: null, weightKg: null, position: null, level: null, goals: null, loadRestrictions: null }} onSubmit={vi.fn()} />);
  expect((screen.getByRole("textbox", { name: /Имя/ }) as HTMLInputElement).value).toBe("Спортивное имя");
});

it("preserves every field transferred from an approved coach application", () => {
  render(<CoachProfileForm initial={{ userId: "u", fullName: "Имя в профиле", sport: "Теннис", experienceYears: null, specialization: "КМС", description: "Опыт: Пять лет\n\nО себе: Тренер" }} onSubmit={vi.fn()} />);
  expect((screen.getByRole("textbox", { name: /Имя/ }) as HTMLInputElement).value).toBe("Имя в профиле");
  expect((screen.getByRole("combobox", { name: /Вид спорта/ }) as HTMLSelectElement).value).toBe("Теннис");
  fireEvent.click(screen.getByRole("button", { name: /^Далее:/ }));
  expect((screen.getByRole("textbox", { name: /Квалификация/ }) as HTMLInputElement).value).toBe("КМС");
  fireEvent.click(screen.getByRole("button", { name: /^Далее:/ }));
  expect((screen.getByRole("textbox", { name: /Опыт и о себе/ }) as HTMLTextAreaElement).value).toContain("Пять лет");
});
