export type HomeworkStatus = "assigned" | "submitted" | "needs_revision" | "accepted";

export interface HomeworkExercise {
  exerciseId: string;
  name: string;
  sets: number | null;
  reps: number | null;
  durationSeconds: number | null;
  restSeconds: number | null;
  description: string | null;
  technique: string | null;
  commonMistakes: string | null;
  warnings: string | null;
  photoFileId: string | null;
  videoFileId: string | null;
}

export interface PersonalHomework {
  id: string;
  bookingId: string;
  title: string;
  instructions: string | null;
  dueAt: string | null;
  status: HomeworkStatus;
  athleteReport: string | null;
  coachFeedback: string | null;
  submittedAt: string | null;
  reviewedAt: string | null;
  createdAt: string;
  exercises: HomeworkExercise[];
}

export interface HomeworkExerciseDto {
  exercise_id: string;
  name: string;
  sets: number | null;
  reps: number | null;
  duration_seconds: number | null;
  rest_seconds: number | null;
  description: string | null;
  technique: string | null;
  common_mistakes: string | null;
  warnings: string | null;
  photo_file_id: string | null;
  video_file_id: string | null;
}

export interface PersonalHomeworkDto {
  id: string;
  booking_id: string;
  title: string;
  instructions: string | null;
  due_at: string | null;
  status: HomeworkStatus;
  athlete_report: string | null;
  coach_feedback: string | null;
  submitted_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  exercises: HomeworkExerciseDto[];
}

export function mapHomework(dto: PersonalHomeworkDto): PersonalHomework {
  return {
    id: dto.id, bookingId: dto.booking_id, title: dto.title, instructions: dto.instructions,
    dueAt: dto.due_at, status: dto.status, athleteReport: dto.athlete_report,
    coachFeedback: dto.coach_feedback, submittedAt: dto.submitted_at, reviewedAt: dto.reviewed_at,
    createdAt: dto.created_at,
    exercises: dto.exercises.map((item) => ({
      exerciseId: item.exercise_id, name: item.name, sets: item.sets, reps: item.reps,
      durationSeconds: item.duration_seconds, restSeconds: item.rest_seconds,
      description: item.description, technique: item.technique, commonMistakes: item.common_mistakes,
      warnings: item.warnings, photoFileId: item.photo_file_id, videoFileId: item.video_file_id,
    })),
  };
}
