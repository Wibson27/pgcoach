-- ============================================================
-- Acme SaaS target schema.
-- Intentionally under-indexed in places so pgcoach has work to do.
-- ============================================================

CREATE TABLE users (
    id              BIGSERIAL PRIMARY KEY,
    email           TEXT NOT NULL UNIQUE,
    full_name       TEXT NOT NULL,
    country_code    CHAR(2) NOT NULL,
    subscription_tier TEXT NOT NULL,         -- 'free' | 'pro' | 'enterprise'
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE subscriptions (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id),
    plan            TEXT NOT NULL,           -- 'free' | 'pro' | 'enterprise'
    status          TEXT NOT NULL,           -- 'active' | 'cancelled' | 'past_due'
    started_at      TIMESTAMPTZ NOT NULL,
    expires_at      TIMESTAMPTZ
);

CREATE TABLE payments (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id),
    amount_cents    BIGINT NOT NULL,
    currency        CHAR(3) NOT NULL,
    status          TEXT NOT NULL,           -- 'succeeded' | 'failed' | 'refunded'
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE events (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id),
    event_type      TEXT NOT NULL,           -- 'login' | 'page_view' | 'api_call' | ...
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    id              BIGSERIAL PRIMARY KEY,
    actor_id        BIGINT REFERENCES users(id),
    action          TEXT NOT NULL,
    resource_type   TEXT NOT NULL,
    resource_id     BIGINT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- A couple of obviously-needed indexes exist, but several are missing on purpose
-- so the agent has something to recommend.
CREATE INDEX idx_subscriptions_user_id ON subscriptions(user_id);
-- intentionally NO index on events(user_id), events(created_at), payments(user_id),
-- audit_log(actor_id), users(country_code), etc.
