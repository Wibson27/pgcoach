-- ============================================================
-- Dedicated read-only role for pgcoach.
-- pgcoach connects as this role to:
--   - read pg_stat_statements
--   - run EXPLAIN (no ANALYZE on writes — selects only)
--   - create hypothetical indexes via hypopg (session-local, no DDL persisted)
-- ============================================================

CREATE ROLE pgcoach_reader WITH LOGIN PASSWORD 'readonly-password-change-me';

-- pg_stat_statements requires pg_read_all_stats (or superuser) to see other users' queries.
GRANT pg_read_all_stats TO pgcoach_reader;

-- Read everything in public schema.
GRANT USAGE ON SCHEMA public TO pgcoach_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pgcoach_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO pgcoach_reader;

-- hypopg functions are session-local; allow execution.
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO pgcoach_reader;
