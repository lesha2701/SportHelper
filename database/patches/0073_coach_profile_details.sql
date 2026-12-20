-- Public coaching information only; verification documents remain private.
ALTER TABLE coach_profiles
    ADD COLUMN IF NOT EXISTS target_audience text CHECK (char_length(target_audience) <= 800),
    ADD COLUMN IF NOT EXISTS training_goals text CHECK (char_length(training_goals) <= 1000),
    ADD COLUMN IF NOT EXISTS training_locations text CHECK (char_length(training_locations) <= 800),
    ADD COLUMN IF NOT EXISTS first_session text CHECK (char_length(first_session) <= 1500);
