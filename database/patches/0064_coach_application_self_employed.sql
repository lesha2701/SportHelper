-- Existing applications stay readable, but must be supplemented before approval.
ALTER TABLE coach_applications
    ADD COLUMN inn TEXT CHECK (inn IS NULL OR inn ~ '^[0-9]{12}$'),
    ADD COLUMN self_employed_confirmed BOOLEAN NOT NULL DEFAULT FALSE;
