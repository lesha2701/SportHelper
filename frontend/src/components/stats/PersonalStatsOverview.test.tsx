import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Metric } from "../../types/metric";
import type { PersonalOverview } from "../../types/stats";
import { ContentSection, ProgressSection, RhythmSection } from "./PersonalStatsOverview";

afterEach(cleanup);

const metric = (id: string, name: string, value: number, recordedDate: string): Metric => ({
  id, userId: "athlete", recordedBy: "athlete", name, unit: "кг", value,
  recordedDate, higherIsBetter: true, source: null, comment: null,
});

const overview: PersonalOverview = {
  completedCount: 3, totalMinutes: 195, averageDurationMinutes: 65, averagePerWeek: 1.5,
  activeDaysThisMonth: 2, thisMonthCount: 2, previousMonthCount: 1, weeklyStreak: 2,
  weekly: [
    { weekStart: "2026-10-05", sessions: 0, minutes: 0 },
    { weekStart: "2026-10-12", sessions: 1, minutes: 60 },
    { weekStart: "2026-10-19", sessions: 0, minutes: 0 },
    { weekStart: "2026-10-26", sessions: 0, minutes: 0 },
    { weekStart: "2026-11-02", sessions: 0, minutes: 0 },
    { weekStart: "2026-11-09", sessions: 1, minutes: 60 },
    { weekStart: "2026-11-16", sessions: 1, minutes: 75 },
    { weekStart: "2026-11-23", sessions: 0, minutes: 0 },
  ],
  workout: { sessions: 1, exercises: 1, sets: 2, reps: 20, volumeKg: 400, seconds: 0, meters: 0,
    topExercises: [{ name: "Приседание", sessions: 1 }] },
};

it("shows a result chart and lets the athlete switch metrics", () => {
  const onAdd = vi.fn();
  render(<ProgressSection metrics={[
    metric("1", "Вес", 80, "2026-11-01"), metric("2", "Вес", 82, "2026-11-20"),
    metric("3", "Жим", 60, "2026-11-01"), metric("4", "Жим", 70, "2026-11-20"),
  ]} records={[]} onAdd={onAdd} />);

  expect(screen.getByRole("img", { name: /Динамика Вес: от 80 до 82/ })).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Показатель"), { target: { value: "Жим\u0000кг" } });
  expect(screen.getByRole("img", { name: /Динамика Жим: от 60 до 70/ })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /Добавить показатель/ }));
  expect(onAdd).toHaveBeenCalledOnce();
});

it("shows completed workout contents and calendar-based rhythm separately", () => {
  render(<><ContentSection overview={overview} /><RhythmSection overview={overview} /></>);
  expect(screen.getByRole("heading", { name: "Что вы тренировали" })).toBeTruthy();
  expect(screen.getByText("Приседание")).toBeTruthy();
  expect(screen.getByText("Объём нагрузки")).toBeTruthy();
  expect(screen.getByText("3 ч 15 мин")).toBeTruthy();
  expect(screen.getByRole("img", { name: /Тренировки за последние восемь недель/ })).toBeTruthy();
});

it("explains how to start when no workout was recorded", () => {
  render(<ContentSection overview={{ ...overview, workout: { ...overview.workout, sessions: 0 } }} />);
  expect(screen.getByText("Здесь появится содержание занятий")).toBeTruthy();
});
