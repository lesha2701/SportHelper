-- Admin review alerts are transactional and use the standard delivery queues.
ALTER TABLE notifications DROP CONSTRAINT IF EXISTS notifications_category_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_category_check
    CHECK (category IN ('training_reminder', 'task_deadline', 'new_training', 'new_match', 'new_task',
                        'booking_requested', 'booking_decided', 'review_requested', 'training_nudge',
                        'payment_update', 'earning_update', 'withdrawal_update', 'finance_admin',
                        'chat_booking', 'chat_team', 'match_offer', 'match_offer_reply',
                        'post_review', 'post_comment', 'session_plan', 'personal_homework',
                        'coach_application_admin'));
