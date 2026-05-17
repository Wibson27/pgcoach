-- pg_stat_statements: tracks query stats (calls, total_time, etc.).
-- hypopg:             creates hypothetical indexes for "what if" EXPLAIN.
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
CREATE EXTENSION IF NOT EXISTS hypopg;
