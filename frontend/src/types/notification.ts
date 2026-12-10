export type NotificationCategory =
  | "training_reminder"
  | "task_deadline"
  | "new_training"
  | "new_match"
  | "new_task"
  | "booking_requested"
  | "booking_decided"
  | "review_requested"
  | "training_nudge"
  | "payment_update"
  | "earning_update"
  | "withdrawal_update"
  | "contest"
  | "coach_application_admin"
  | "finance_admin"
  | "chat_booking"
  | "chat_team"
  | "match_offer"
  | "match_offer_reply"
  | "post_review"
  | "post_comment"
  | "session_plan"
  | "personal_homework";

export const NOTIFICATION_CATEGORY_LABELS: Record<NotificationCategory, string> = {
  training_reminder: "Напоминания о тренировках",
  task_deadline: "Напоминания о дедлайнах заданий",
  new_training: "Новые тренировки в команде",
  new_match: "Новые матчи",
  new_task: "Новые задания",
  booking_requested: "Новые заявки на тренировку (для тренера)",
  booking_decided: "Статус моих заявок на тренировку",
  review_requested: "Просьба оставить отзыв о тренере",
  training_nudge: "Напоминания «Пора потренироваться»",
  payment_update: "Статус оплаты тренировок",
  earning_update: "Поступления на баланс (для тренера)",
  withdrawal_update: "Статус заявок на вывод (для тренера)",
  contest: "Конкурсы и получение призов",
  coach_application_admin: "Заявки тренеров на проверку (для администратора)",
  finance_admin: "Финансовые события (для администратора)",
  chat_booking: "Сообщения в чате личной тренировки",
  chat_team: "Сообщения в чате команды",
  match_offer: "Предложения клиентов из подбора (для тренера)",
  match_offer_reply: "Ответы тренеров на мою заявку на подбор",
  post_review: "Решения администраторов по моим статьям",
  post_comment: "Комментарии к моим статьям",
  session_plan: "Изменения плана личного занятия",
  personal_homework: "Домашние задания после занятий",
};

export interface NotificationPreference {
  category: NotificationCategory;
  enabled: boolean;
}

export interface NotificationItemDto {
  id: string;
  category: NotificationCategory;
  title: string;
  body: string;
  entity_type: string;
  entity_id: string;
  send_at: string;
  read_at: string | null;
}

export interface NotificationItem {
  id: string;
  category: NotificationCategory;
  title: string;
  body: string;
  entityType: string;
  entityId: string;
  sendAt: string;
  readAt: string | null;
}

export function mapNotificationItemDto(dto: NotificationItemDto): NotificationItem {
  return {
    id: dto.id,
    category: dto.category,
    title: dto.title,
    body: dto.body,
    entityType: dto.entity_type,
    entityId: dto.entity_id,
    sendAt: dto.send_at,
    readAt: dto.read_at,
  };
}
