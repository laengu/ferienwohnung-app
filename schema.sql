CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE TABLE IF NOT EXISTS users (
 id BIGSERIAL PRIMARY KEY, username TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL,
 password_hash TEXT NOT NULL, is_admin BOOLEAN NOT NULL DEFAULT FALSE,
 active BOOLEAN NOT NULL DEFAULT TRUE, totp_secret TEXT, totp_enabled BOOLEAN NOT NULL DEFAULT FALSE,
 recovery_hashes TEXT[] NOT NULL DEFAULT '{}', created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bookings (
 id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id),
 arrival DATE NOT NULL, departure DATE NOT NULL,
 cancelled_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 CHECK (arrival < departure),
 CONSTRAINT no_overlapping_bookings EXCLUDE USING gist (daterange(arrival, departure, '[)') WITH &&) WHERE (cancelled_at IS NULL)
);
CREATE TABLE IF NOT EXISTS push_subscriptions (
 id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 endpoint TEXT NOT NULL UNIQUE, p256dh TEXT NOT NULL, auth TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS login_attempts (
 bucket TEXT PRIMARY KEY, attempts INTEGER NOT NULL, window_start TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS push_outbox (
 id BIGSERIAL PRIMARY KEY, payload TEXT NOT NULL, claimed_at TIMESTAMPTZ,
 attempts INTEGER NOT NULL DEFAULT 0, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- V3: non-destructive migration for existing bookings
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS guest_name TEXT;
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS cleaning BOOLEAN NOT NULL DEFAULT FALSE;
UPDATE bookings b SET guest_name=u.display_name FROM users u WHERE b.user_id=u.id AND (b.guest_name IS NULL OR b.guest_name='');

-- V3.8: one immutable year-end snapshot, published once per year.
CREATE TABLE IF NOT EXISTS annual_reports (
 year INTEGER PRIMARY KEY CHECK (year BETWEEN 2026 AND 9998),
 report JSONB NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 push_queued_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- V3.13: administrators can reset a password (revokes signed-in sessions)
-- and delete users without losing historical booking references.
ALTER TABLE users ADD COLUMN IF NOT EXISTS session_version BIGINT NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;
