import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getPersonalHomework, createPersonalHomework, submitPersonalHomework, reviewPersonalHomework } from "../../api/personalHomework";
import { listMyExercises } from "../../api/exercises";
import { getPlan } from "../../api/plans";
import { listMyTemplates } from "../../api/taskTemplates";
import type { Booking } from "../../types/booking";
import type { PersonalHomework } from "../../types/personalHomework";
import { PersonalHomeworkCard } from "./PersonalHomeworkCard";

vi.mock("../../api/personalHomework", () => ({ getPersonalHomework: vi.fn(), createPersonalHomework: vi.fn(), submitPersonalHomework: vi.fn(), reviewPersonalHomework: vi.fn() }));
vi.mock("../../api/exercises", () => ({ listMyExercises: vi.fn() }));
vi.mock("../../api/plans", () => ({ getPlan: vi.fn() }));
vi.mock("../../api/taskTemplates", () => ({ listMyTemplates: vi.fn() }));

const booking = { id: "b1", status: "confirmed", trainingStatus: "completed", trainingPlanId: "p1" } as Booking;
const homework: PersonalHomework = {
  id: "h1", bookingId: "b1", title: "Броски после занятия", instructions: "Без спешки", dueAt: null,
  status: "assigned", athleteReport: null, coachFeedback: null, submittedAt: null, reviewedAt: null,
  createdAt: "2026-11-29T10:00:00Z", exercises: [{
    exerciseId: "e1", name: "Броски", sets: 3, reps: 10, durationSeconds: null, restSeconds: 30,
    description: "С пяти точек", technique: "Держите локоть под мячом", commonMistakes: null,
    warnings: null, photoFileId: null, videoFileId: null,
  }],
};

beforeEach(() => {
  vi.mocked(getPersonalHomework).mockReset();
  vi.mocked(createPersonalHomework).mockReset();
  vi.mocked(submitPersonalHomework).mockReset();
  vi.mocked(reviewPersonalHomework).mockReset();
  vi.mocked(listMyExercises).mockReset();
  vi.mocked(getPlan).mockReset();
  vi.mocked(listMyTemplates).mockReset();
  vi.mocked(listMyTemplates).mockResolvedValue([]);
});
afterEach(cleanup);

it("prefills the coach's assignment from the session plan and sends it to the athlete", async () => {
  vi.mocked(getPersonalHomework).mockResolvedValue(null);
  vi.mocked(listMyExercises).mockResolvedValue([{ id: "e1", name: "Броски", sport: "Баскетбол", sets: 3, reps: 10, durationSeconds: null, restSeconds: 30 }] as never);
  vi.mocked(getPlan).mockResolvedValue({ id: "p1", exercises: [{ exerciseId: "e1" }] } as never);
  vi.mocked(createPersonalHomework).mockResolvedValue(homework);
  render(<PersonalHomeworkCard token="t" booking={booking} role="coach" />);

  fireEvent.click(await screen.findByRole("button", { name: /Назначить задание/ }));
  await screen.findByText("Броски");
  await waitFor(() => expect((screen.getByRole("checkbox") as HTMLInputElement).checked).toBe(true));
  fireEvent.click(screen.getByRole("button", { name: "Отправить спортсмену" }));
  await waitFor(() => expect(createPersonalHomework).toHaveBeenCalledWith("t", "b1", expect.objectContaining({ exercise_ids: ["e1"] })));
  expect(await screen.findByText("Броски после занятия")).not.toBeNull();
});

it("shows the exercise technique and lets the athlete submit a report", async () => {
  vi.mocked(getPersonalHomework).mockResolvedValue(homework);
  vi.mocked(submitPersonalHomework).mockResolvedValue({ ...homework, status: "submitted", athleteReport: "Сделал три подхода" });
  render(<PersonalHomeworkCard token="t" booking={booking} role="athlete" />);

  fireEvent.click(await screen.findByText("Броски"));
  expect(screen.getByText(/Держите локоть под мячом/)).not.toBeNull();
  fireEvent.change(screen.getByRole("textbox", { name: "Как прошло выполнение" }), { target: { value: "Сделал три подхода" } });
  fireEvent.click(screen.getByRole("button", { name: "Отправить отчёт тренеру" }));
  await waitFor(() => expect(submitPersonalHomework).toHaveBeenCalledWith("t", "h1", "Сделал три подхода"));
  expect(await screen.findByText("На проверке у тренера")).not.toBeNull();
});
