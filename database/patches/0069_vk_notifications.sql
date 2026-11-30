-- VK is an optional notification destination. The website identity remains separate.
ALTER TABLE users ADD COLUMN IF NOT EXISTS vk_id BIGINT UNIQUE;

ALTER TABLE auth_tokens DROP CONSTRAINT IF EXISTS auth_tokens_purpose_check;
ALTER TABLE auth_tokens ADD CONSTRAINT auth_tokens_purpose_check CHECK (purpose IN (
    'email_verify', 'password_reset', 'email_change', 'telegram_claim', 'telegram_link', 'vk_link'
));

-- Independent retries: Telegram and VK may succeed or fail separately.
CREATE TABLE IF NOT EXISTS vk_notification_deliveries (
    notification_id UUID PRIMARY KEY REFERENCES notifications(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed', 'cancelled')),
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ,
    last_error TEXT
);
CREATE INDEX IF NOT EXISTS vk_notification_deliveries_due
    ON vk_notification_deliveries (next_attempt_at) WHERE status = 'pending';
