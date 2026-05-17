-- ============================================================
-- Seed realistic-ish data so EXPLAIN ANALYZE shows interesting plans.
-- Volumes chosen to make seq scans hurt but keep init under ~30s.
--   users:        10,000
--   subscriptions: 12,000
--   payments:     80,000
--   events:      400,000
--   audit_log:   150,000
-- ============================================================

-- Users
INSERT INTO users (email, full_name, country_code, subscription_tier, created_at)
SELECT
    'user' || g || '@acme.test',
    'User ' || g,
    (ARRAY['US','GB','DE','JP','ID','IN','BR','FR','CA','AU'])[1 + (g % 10)],
    (ARRAY['free','pro','enterprise'])[1 + (g % 3)],
    now() - (random() * interval '365 days')
FROM generate_series(1, 10000) AS g;

-- Subscriptions (roughly 1.2 per user)
INSERT INTO subscriptions (user_id, plan, status, started_at, expires_at)
SELECT
    1 + (g % 10000),
    (ARRAY['free','pro','enterprise'])[1 + (g % 3)],
    (ARRAY['active','cancelled','past_due'])[1 + (g % 3)],
    now() - (random() * interval '365 days'),
    CASE WHEN g % 4 = 0 THEN NULL ELSE now() + (random() * interval '180 days') END
FROM generate_series(1, 12000) AS g;

-- Payments
INSERT INTO payments (user_id, amount_cents, currency, status, created_at)
SELECT
    1 + (g % 10000),
    (1000 + (random() * 50000))::bigint,
    (ARRAY['USD','EUR','JPY','GBP'])[1 + (g % 4)],
    (ARRAY['succeeded','succeeded','succeeded','failed','refunded'])[1 + (g % 5)],
    now() - (random() * interval '365 days')
FROM generate_series(1, 80000) AS g;

-- Events (largest table)
INSERT INTO events (user_id, event_type, payload, created_at)
SELECT
    1 + (g % 10000),
    (ARRAY['login','logout','page_view','api_call','signup','purchase','error'])[1 + (g % 7)],
    jsonb_build_object(
        'session_id', md5(g::text),
        'ip',         '192.168.' || ((g / 256) % 256) || '.' || (g % 256)
    ),
    now() - (random() * interval '90 days')
FROM generate_series(1, 400000) AS g;

-- Audit log
INSERT INTO audit_log (actor_id, action, resource_type, resource_id, created_at)
SELECT
    1 + (g % 10000),
    (ARRAY['create','update','delete','view'])[1 + (g % 4)],
    (ARRAY['user','subscription','payment','event'])[1 + (g % 4)],
    1 + (g % 10000),
    now() - (random() * interval '180 days')
FROM generate_series(1, 150000) AS g;

-- Update planner statistics
ANALYZE users;
ANALYZE subscriptions;
ANALYZE payments;
ANALYZE events;
ANALYZE audit_log;
