import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import { PlayerProfileForm } from "./PlayerProfileForm";
import { CoachProfileForm } from "./CoachProfileForm";

vi.mock("../../context/AuthContext", () => ({ useAuth: () => ({ state: { status: "ready", user: { firstName: "Алиса", lastName: "Иванова" } } }) }));
vi.mock("../../api/sports", () => ({ listSports: async () => ["Теннис"] }));
afterEach(cleanup);
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const value = (label: string | RegExp) => (screen.getByLabelText(label) as HTMLInputElement).value;
const forward = () => fireEvent.click(screen.getByRole("button", { name: /^Далее:/ }));
const back = () => fireEvent.click(screen.getAllByRole("button", { name: "Назад" }).at(-1)!);
async function sport() { await screen.findByRole("option", { name: "Теннис" }); type(/Вид спорта/, "Теннис"); }

it("retains every player field through three steps and sends only the final draft", async () => {
  const save = vi.fn(async () => {});
  render(<PlayerProfileForm initial={null} onSubmit={save} />);
  expect(screen.getByText("Шаг 1 из 3")).toBeTruthy();
  await sport(); type(/Имя/, "Новое имя"); type(/Уровень/, "advanced"); type(/Игровая позиция/, "Защитник"); forward();
  type(/Возраст/, "24"); type(/Рост, см/, "180"); type(/Вес, кг/, "80.5"); forward();
  type("Цели", "Улучшить бросок"); type("Ограничения по нагрузке", "Без прыжков");
  back(); expect(value(/Рост, см/)).toBe("180"); back();
  expect(value(/Имя/)).toBe("Новое имя"); expect(value(/Игровая позиция/)).toBe("Защитник"); expect(value(/Уровень/)).toBe("advanced");
  forward(); expect(value(/Вес, кг/)).toBe("80.5"); forward(); expect(value("Цели")).toBe("Улучшить бросок");
  expect(save).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await waitFor(() => expect(save).toHaveBeenCalledWith({ full_name: "Новое имя", sport: "Теннис", age: 24, height_cm: 180, weight_kg: 80.5, position: "Защитник", level: "advanced", goals: "Улучшить бросок", load_restrictions: "Без прыжков" }));
});
it("allows skipping optional player fields and preserves nulls", async () => {
  const save = vi.fn(async () => {});
  render(<PlayerProfileForm initial={null} onSubmit={save} />);
  await sport(); forward(); forward(); fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await waitFor(() => expect(save).toHaveBeenCalledWith(expect.objectContaining({ full_name: "Алиса Иванова", age: null, height_cm: null, weight_kg: null, goals: null, load_restrictions: null })));
});
it("validates the visible physical-data step before leaving it", async () => {
  const save = vi.fn(); render(<PlayerProfileForm initial={null} onSubmit={save} />);
  forward(); expect(screen.getByRole("alert").textContent).toBe("Выберите вид спорта.");
  await sport(); forward(); type(/Возраст/, "2"); forward();
  expect(screen.getByText("Шаг 2 из 3")).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toContain("Возраст");
  type(/Возраст/, "25"); forward(); expect(screen.getByText("Шаг 3 из 3")).toBeTruthy();
  expect(save).not.toHaveBeenCalled();
});
it("keeps coach fields, including zero experience, through reverse navigation", async () => {
  const save = vi.fn(async () => {});
  render(<CoachProfileForm initial={{ userId: "u", fullName: "Тренер", sport: "Теннис", experienceYears: 0, specialization: "КМС", description: "Из анкеты" }} onSubmit={save} />);
  forward(); expect(value(/Опыт, лет/)).toBe("0"); expect(value(/Квалификация/)).toBe("КМС");
  type(/Квалификация/, "Лицензия тренера"); forward(); expect(value(/Опыт и о себе/)).toBe("Из анкеты");
  type(/Опыт и о себе/, "Новое описание"); back(); expect(value(/Квалификация/)).toBe("Лицензия тренера"); forward();
  fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await waitFor(() => expect(save).toHaveBeenCalledWith({ full_name: "Тренер", sport: "Теннис", experience_years: 0, specialization: "Лицензия тренера", description: "Новое описание", target_audience: null, training_goals: null, training_locations: null, first_session: null }));
});
it("server errors reopen the corresponding step without discarding later player fields", async () => {
  const save = vi.fn().mockRejectedValueOnce(new ApiError(422, "invalid_name", "Исправьте имя", "full_name")).mockResolvedValueOnce(undefined);
  render(<PlayerProfileForm initial={null} onSubmit={save} />);
  await sport(); forward(); type(/Возраст/, "25"); forward(); type("Цели", "Цель сохранена");
  fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await screen.findByText("Исправьте имя"); expect(screen.getByText("Шаг 1 из 3")).toBeTruthy();
  type(/Имя/, "Исправленное имя"); forward(); expect(value(/Возраст/)).toBe("25"); forward(); expect(value("Цели")).toBe("Цель сохранена");
  fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
});

it("retains public coaching details across steps and pre-fills them when editing", async () => {
  const save = vi.fn(async () => {});
  render(<CoachProfileForm initial={{ userId: "u", fullName: "Тренер", sport: "Теннис", experienceYears: 5, specialization: null, description: null, targetAudience: "Новички", trainingGoals: "Улучшить подачу", trainingLocations: "Москва, Сокол", firstSession: "Знакомство и разминка" }} onSubmit={save} />);
  forward(); expect(value("Кому подойдут занятия")).toBe("Новички");
  type("С какими целями помогаете", "Подготовка к турниру"); forward();
  expect(value(/Где проходят занятия/)).toBe("Москва, Сокол");
  type("Как проходит первая тренировка", "Оценка техники и план занятий");
  back(); expect(value("С какими целями помогаете")).toBe("Подготовка к турниру"); forward();
  expect(value("Как проходит первая тренировка")).toBe("Оценка техники и план занятий");
  fireEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await waitFor(() => expect(save).toHaveBeenCalledWith(expect.objectContaining({ target_audience: "Новички", training_goals: "Подготовка к турниру", training_locations: "Москва, Сокол", first_session: "Оценка техники и план занятий" })));
});
