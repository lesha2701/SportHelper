-- A failed messenger delivery must not postpone the notification in the website bell.
-- send_at is the event/reminder time; next_attempt_at is only the transport retry time.
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS next_attempt_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS notifications_retry_due ON notifications (next_attempt_at)
WHERE status = 'pending' AND next_attempt_at IS NOT NULL;
