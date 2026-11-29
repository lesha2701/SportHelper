import { apiRequest } from "./client";
import { mapHomework, type PersonalHomework, type PersonalHomeworkDto } from "../types/personalHomework";

export async function getPersonalHomework(token: string, bookingId: string): Promise<PersonalHomework | null> {
  const dto = await apiRequest<PersonalHomeworkDto | null>(`/api/personal-homework/booking/${bookingId}`, { token });
  return dto ? mapHomework(dto) : null;
}

export async function createPersonalHomework(token: string, bookingId: string, input: {
  title: string; instructions: string | null; due_at: string | null; exercise_ids: string[];
}): Promise<PersonalHomework> {
  const dto = await apiRequest<PersonalHomeworkDto>(`/api/personal-homework/booking/${bookingId}`, {
    token, method: "POST", body: input, successMessage: "Задание отправлено спортсмену",
  });
  return mapHomework(dto);
}

export async function submitPersonalHomework(token: string, id: string, report: string): Promise<PersonalHomework> {
  const dto = await apiRequest<PersonalHomeworkDto>(`/api/personal-homework/${id}/submit`, {
    token, method: "POST", body: { report }, successMessage: "Отчёт отправлен тренеру",
  });
  return mapHomework(dto);
}

export async function reviewPersonalHomework(token: string, id: string, decision: "accepted" | "needs_revision", feedback: string | null): Promise<PersonalHomework> {
  const dto = await apiRequest<PersonalHomeworkDto>(`/api/personal-homework/${id}/review`, {
    token, method: "POST", body: { decision, feedback }, successMessage: "Проверка сохранена",
  });
  return mapHomework(dto);
}
