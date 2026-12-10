-- Monthly activity contests. Period dates are Moscow wall dates; end_date is exclusive.
CREATE TABLE contests (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(), month DATE NOT NULL UNIQUE CHECK (extract(day FROM month)=1),
 title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
 theme TEXT NOT NULL DEFAULT 'energy' CHECK(theme IN ('winter','energy','classic')),
 banner_url TEXT CHECK(length(banner_url)<=1000),
 start_date DATE NOT NULL, end_date DATE NOT NULL, review_until TIMESTAMPTZ NOT NULL,
 published BOOLEAN NOT NULL DEFAULT false, finalized_at TIMESTAMPTZ, finalized_by UUID REFERENCES users(id),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 CHECK(start_date>=month AND end_date>start_date), CHECK((finalized_at IS NULL)=(finalized_by IS NULL))
);
CREATE TABLE contest_prizes (
 contest_id UUID NOT NULL REFERENCES contests(id), place SMALLINT NOT NULL CHECK(place BETWEEN 1 AND 3),
 title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 160), description TEXT NOT NULL DEFAULT '' CHECK(length(description)<=2000),
 PRIMARY KEY(contest_id,place)
);
CREATE TABLE contest_participants (
 contest_id UUID NOT NULL REFERENCES contests(id), user_id UUID NOT NULL REFERENCES users(id),
 joined_at TIMESTAMPTZ NOT NULL DEFAULT now(), rules_version TEXT NOT NULL CHECK(rules_version='2026-12-v1'),
 PRIMARY KEY(contest_id,user_id)
);
CREATE TABLE contest_exclusions (
 contest_id UUID NOT NULL REFERENCES contests(id), booking_id UUID NOT NULL REFERENCES bookings(id),
 reason TEXT NOT NULL CHECK(length(reason) BETWEEN 5 AND 1000), admin_id UUID NOT NULL REFERENCES users(id),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY(contest_id,booking_id)
);
CREATE INDEX IF NOT EXISTS bookings_contest_training ON bookings(training_id) WHERE status='confirmed';
CREATE INDEX IF NOT EXISTS bookings_contest_period ON bookings(starts_at) WHERE status='confirmed';
-- Final ranking and the exact eligible booking ledger are frozen in one transaction.
CREATE TABLE contest_results (
 contest_id UUID NOT NULL REFERENCES contests(id), user_id UUID NOT NULL REFERENCES users(id),
 place INTEGER NOT NULL CHECK(place>0), training_count INTEGER NOT NULL CHECK(training_count>0), active_days INTEGER NOT NULL,
 reached_at TIMESTAMPTZ NOT NULL, PRIMARY KEY(contest_id,user_id), UNIQUE(contest_id,place)
);
CREATE TABLE contest_counted_bookings (
 contest_id UUID NOT NULL REFERENCES contests(id), booking_id UUID NOT NULL REFERENCES bookings(id),
 user_id UUID NOT NULL REFERENCES users(id), PRIMARY KEY(contest_id,booking_id)
);
CREATE TABLE contest_awards (
 contest_id UUID NOT NULL, user_id UUID NOT NULL, delivered_at TIMESTAMPTZ, received_at TIMESTAMPTZ,
 public_note TEXT NOT NULL DEFAULT '' CHECK(length(public_note)<=1000),
 PRIMARY KEY(contest_id,user_id), FOREIGN KEY(contest_id,user_id) REFERENCES contest_results(contest_id,user_id),
 CHECK(received_at IS NULL OR delivered_at IS NOT NULL)
);
CREATE TABLE contest_messages (
 id BIGSERIAL PRIMARY KEY, contest_id UUID NOT NULL, user_id UUID NOT NULL,
 sender_id UUID NOT NULL REFERENCES users(id), from_admin BOOLEAN NOT NULL,
 body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000), created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 FOREIGN KEY(contest_id,user_id) REFERENCES contest_awards(contest_id,user_id)
);
CREATE INDEX contest_messages_thread ON contest_messages(contest_id,user_id,id);
INSERT INTO contests(month,title,theme,start_date,end_date,review_until,published)
VALUES ('2026-12-01','Новогодний вызов','winter','2026-12-11','2027-01-01','2027-01-04 00:00:00+03',true);
INSERT INTO contest_prizes(contest_id,place,title,description)
SELECT id, p.place,p.title,'Для победителей из всех регионов. Формат и детали получения согласуем с командой платформы.'
FROM contests CROSS JOIN (VALUES (1,'Бесплатная тренировка с топ-тренером'),(2,'Билеты на игру'),(3,'Спортинвентарь')) AS p(place,title)
WHERE month='2026-12-01';
ALTER TABLE notifications DROP CONSTRAINT notifications_category_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_category_check CHECK(category IN (
 'training_reminder','task_deadline','new_training','new_match','new_task','booking_requested','booking_decided','review_requested','training_nudge',
 'payment_update','earning_update','withdrawal_update','finance_admin','chat_booking','chat_team','match_offer','match_offer_reply','post_review','post_comment',
 'session_plan','personal_homework','coach_application_admin','contest'));
