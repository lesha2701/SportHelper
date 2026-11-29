-- A private follow-up for one confirmed marketplace session. Team tasks remain unchanged.
CREATE TABLE personal_homework (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id UUID NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (char_length(title) BETWEEN 1 AND 160),
    instructions TEXT CHECK (instructions IS NULL OR char_length(instructions) <= 2000),
    due_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'assigned' CHECK (status IN ('assigned', 'submitted', 'needs_revision', 'accepted')),
    athlete_report TEXT,
    coach_feedback TEXT,
    submitted_at TIMESTAMPTZ,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX personal_homework_due ON personal_homework(due_at) WHERE status IN ('assigned', 'needs_revision');
CREATE TRIGGER personal_homework_set_updated_at BEFORE UPDATE ON personal_homework
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE personal_homework_exercises (
    homework_id UUID NOT NULL REFERENCES personal_homework(id) ON DELETE CASCADE,
    exercise_id UUID NOT NULL REFERENCES exercises(id),
    order_index INTEGER NOT NULL,
    -- Snapshot the prescription so later library edits do not change what was assigned.
    name TEXT NOT NULL,
    sets INTEGER,
    reps INTEGER,
    duration_seconds INTEGER,
    rest_seconds INTEGER,
    PRIMARY KEY (homework_id, exercise_id)
);
CREATE INDEX personal_homework_exercise_access ON personal_homework_exercises(exercise_id);

ALTER TABLE notifications DROP CONSTRAINT IF EXISTS notifications_category_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_category_check
    CHECK (category IN ('training_reminder', 'task_deadline', 'new_training', 'new_match', 'new_task',
                        'booking_requested', 'booking_decided', 'review_requested', 'training_nudge',
                        'payment_update', 'earning_update', 'withdrawal_update', 'finance_admin',
                        'chat_booking', 'chat_team', 'match_offer', 'match_offer_reply',
                        'post_review', 'post_comment', 'session_plan', 'personal_homework'));
ALTER TABLE notification_preferences DROP CONSTRAINT IF EXISTS notification_preferences_category_check;
ALTER TABLE notification_preferences ADD CONSTRAINT notification_preferences_category_check
    CHECK (category IN ('training_reminder', 'task_deadline', 'new_training', 'new_match', 'new_task',
                        'booking_requested', 'booking_decided', 'review_requested', 'training_nudge',
                        'chat_booking', 'chat_team', 'session_plan', 'personal_homework'));
