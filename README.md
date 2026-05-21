# pgcoach

**A Postgres query-health advisor with a bounded LLM agent.**

pgcoach watches `pg_stat_statements` on a Postgres instance, captures the EXPLAIN plan for each slow query, detects regressions over time, and runs a LangGraph agent that proposes missing indexes — then mechanically validates each proposal with `hypopg` before showing it to a human.

The agent never executes DDL on the target. Every recommendation is a *proposal* that an engineer accepts or rejects from a dashboard.

---

## What problem it solves

Production Postgres slowly rots. Tables grow, predicates change, and queries that used to be cheap quietly become expensive. DBAs are expensive and most teams don't have one. Tools like pganalyze and EverSQL sell exactly this — paid SaaS that watches `pg_stat_statements`, surfaces slow queries, and suggests indexes.

pgcoach is a small, self-hostable take on the same shape, with the LLM scoped to *advisor*, not *actor*.

---

## Architecture

```
                     ┌────────────────────┐
                     │  Next.js dashboard │
                     │  http://:3001      │
                     └─────────┬──────────┘
                               │  REST + SSE
                     ┌─────────▼──────────┐
                     │  FastAPI (api)     │   uvicorn, sse-starlette
                     │  http://:8013      │
                     └─────────┬──────────┘
                               │  asyncpg/SQLAlchemy
                     ┌─────────▼──────────┐
                     │  coach-db          │   pgcoach's own data
                     │  Postgres 16       │
                     └────────────────────┘
                               ▲                          ┌──────────────────┐
                               │ writes observations,     │  workload-gen    │
                               │ plans, recommendations   │  fires SELECTs   │
                     ┌─────────┴──────────┐                └────────┬─────────┘
                     │  worker            │                         │
                     │  (poll + agent)    │   psycopg               ▼
                     │                    │───────────────► ┌──────────────────┐
                     └─────────┬──────────┘   pg_stat_     │  target-db       │
                               │              statements,   │  Postgres 16     │
                               │              EXPLAIN,      │  + pg_stat_state-│
                               │              hypopg        │    ments         │
                               │                            │  + hypopg        │
                     ┌─────────▼──────────┐                └──────────────────┘
                     │  redis             │   pub/sub for live SSE
                     └────────────────────┘
```

Seven containers via `docker compose up`:

| Service       | Image                | Port | Role |
|---------------|----------------------|------|------|
| `target-db`   | postgres:16 + hypopg | `5437` | The database being watched. Seeded SaaS schema. |
| `coach-db`    | postgres:16-alpine   | `5438` | Stores observations, plans, regressions, recommendations. |
| `redis`       | redis:7-alpine       | `6384` | Pub/sub between worker → api → browser. |
| `api`         | python:3.12-slim     | `8013` | FastAPI REST + SSE. |
| `worker`      | python:3.12-slim     | — | Polling loop + LangGraph agent. |
| `workload`    | python:3.12-slim     | — | Fires realistic SELECTs at `target-db` to give it traffic. |
| `web`         | node:20-alpine       | `3001` | Next.js 15 dashboard. |

---

## Tech Stack

| Layer | Technology |
|---|---|
| API framework | FastAPI, Uvicorn, Pydantic v2 |
| Agent | LangGraph, langchain-openai (GPT-4o-mini default) |
| Database | PostgreSQL 16 (x2), asyncpg (async), psycopg v3 (sync target access) |
| Extensions | pg_stat_statements (query stats), hypopg (hypothetical indexes) |
| ORM / migrations | SQLAlchemy 2.0 (async), Alembic |
| Real-time | Redis pub/sub, SSE via sse-starlette |
| Frontend | Next.js 15, React 19, TanStack Query, Recharts, Tailwind CSS |
| Serialization | orjson |
| Logging | structlog (JSON) |
| Testing | pytest, pytest-asyncio |

---

## The agent's role (bounded)

LangGraph topology:

```
START → gather_context → propose → validate → write → END
```

| Node            | What it does                                                                    | Side effects |
|-----------------|---------------------------------------------------------------------------------|--------------|
| `gather_context`| Pulls schema/index/row-count for the tables referenced in the plan.             | Read-only on target-db |
| `propose`       | LLM forced into a Pydantic schema: up to 3 candidate `CREATE INDEX` statements. | LLM call only |
| `validate`      | For each candidate: `hypopg_create_index → EXPLAIN → hypopg_reset`. Picks the best, drops anything under 10% projected improvement. | Read-only on target-db |
| `write`         | LLM drafts a markdown writeup with before/after costs and tradeoffs.            | LLM call only |

What the agent **cannot** do:
- Run DDL on the target (no `CREATE INDEX` for real — only hypothetical)
- Run `ANALYZE` (no executing the query, only the planner)
- Decide on its own — every recommendation has a `pending` status until a human clicks Accept/Reject
- See credentials (the `OPENAI_API_KEY` lives in env vars, never in prompts)

This is the production AI deployment pattern: AI investigates, human decides.

---

## What the worker does

Every `PGCOACH_POLL_INTERVAL_SECONDS` (default 30):

1. Read top-K rows from `pg_stat_statements` on `target-db`.
2. For each, write a `query_observation` snapshot.
3. `EXPLAIN (GENERIC_PLAN, FORMAT JSON)` — `GENERIC_PLAN` is what lets us EXPLAIN normalized queries with `$1, $2` placeholders (Postgres 16+).
4. Persist the plan, extract `Total Cost` and walk the tree to check for `Seq Scan`.
5. Compare against the last 10 plans for this `queryid`:
   - `cost_spike` — current cost ≥ 2× rolling median
   - `plan_shape_change` — root Node Type or join order differs from previous
   - `new_seq_scan` — baseline had no Seq Scan; current does
6. Publish events to Redis so the dashboard updates live.
7. If the query is interesting (Seq Scan or first-seen), enqueue an agent run.

---

## Manual prerequisites

1. **Docker Desktop** (or Docker Engine + Compose v2).
2. **An OpenAI API key**. Get one at <https://platform.openai.com/api-keys>.
3. Ports `5437`, `5438`, `6384`, `8013`, `3001` available.
4. Copy `.env.example` to `.env` and fill in:
   ```
   OPENAI_API_KEY=sk-your-real-key-here
   ```
   Everything else has working defaults for local dev.

---

## Run it

```bash
make up          # builds + starts everything in the background
make logs        # tail logs
make ps          # see service status
```

- Dashboard:  <http://localhost:3001>
- API docs:   <http://localhost:8013/docs>
- target-db:  `localhost:5437` (psql with user `postgres`, password `postgres`)
- coach-db:   `localhost:5438`

First-time startup takes a minute: target-db seeds ~650k rows, coach-db runs migrations, the worker starts polling, the workload generator starts firing queries. Within 30-60s you'll see queries appear on the dashboard and recommendations follow shortly.

To tear down: `make down`. To wipe data too: `make clean`.

---

## Useful commands

```bash
make psql-target            # interactive psql against target-db
make psql-coach             # interactive psql against coach-db
make test                   # pytest suite (unit + smoke)
make lint                   # ruff check
make migrate                # alembic upgrade head (runs automatically on api start)
```

A few SQL recipes for poking around:

```sql
-- target-db: see what pg_stat_statements has
\c acme
SELECT queryid, calls, mean_exec_time, query
FROM pg_stat_statements
ORDER BY total_exec_time DESC LIMIT 10;

-- coach-db: see the agent's recommendations
\c pgcoach
SELECT id, queryid, status, projected_improvement_pct, proposal->>'ddl' AS ddl
FROM recommendations ORDER BY created_at DESC;
```

---

## Repository layout

```
pgcoach/
├── docker-compose.yml
├── Makefile
├── .env.example
├── alembic.ini
├── pyproject.toml
├── docker/
│   ├── Dockerfile.python              # api + worker + workload image
│   └── target-db/
│       ├── Dockerfile                 # postgres:16 + hypopg
│       └── init/
│           ├── 01_extensions.sql
│           ├── 02_schema.sql          # SaaS-ish schema, intentionally under-indexed
│           ├── 03_seed.sql            # ~650k rows
│           └── 04_reader_role.sql     # least-privilege role for pgcoach
├── migrations/                        # Alembic for coach-db
├── pgcoach/
│   ├── core/                          # config, logging, db, models, schemas, events, target_db client
│   ├── api/                           # FastAPI routes + SSE
│   ├── worker/                        # polling loop + regression detector
│   ├── agent/                         # LangGraph nodes, prompts, tool schemas
│   └── workload/                      # workload generator
├── tests/
│   ├── unit/                          # pure-logic tests (regression, plan walker, filter)
│   └── integration/                   # FastAPI smoke tests (no live DB)
├── web/                               # Next.js 15 dashboard
└── .github/workflows/ci.yml           # lint + test (Python) + build (web)
```

---

## Design decisions & tradeoffs (the honest list)

**Why `EXPLAIN` without `ANALYZE`?**
`ANALYZE` actually executes the query. Running customer queries on a production database is not something a third-party tool should be doing without explicit configuration. v1 uses plan cost (the planner's estimate) as a proxy. Future work: a `PGCOACH_RUN_ON_REPLICA` mode that uses a read replica DSN for ANALYZE.

**Why `GENERIC_PLAN`?**
`pg_stat_statements` stores queries with `$1, $2` placeholders. Plain `EXPLAIN` refuses to plan these. `GENERIC_PLAN` (PG 16+) asks the planner to produce a parameter-free plan — exactly what we want for structural cost analysis.

**Why `hypopg` instead of just creating real indexes?**
Indexes cost write amplification. Creating one for evaluation and dropping it is invasive. `hypopg` creates a hypothetical entry that the planner uses for cost estimation; nothing is built on disk and the entry is session-local.

**Why not Kafka?**
Single-instance v1 doesn't need it. Redis Streams (and here, plain Redis pub/sub for live events) is honest at this scale. Switching to Kafka without a real volume justification is cosplay.

**Why SSE and not WebSocket?**
One-way (server → browser), reconnection is automatic, debuggable with `curl`. Less code, fewer ways to break. Upgrade to WebSocket if/when the dashboard needs bidirectional traffic.

**Why a separate `coach-db`?**
Two reasons: (1) we'd otherwise need to install hypopg's writes alongside our own data on the same instance, conflating concerns; (2) in real deployments the customer's Postgres is operated separately from pgcoach's metadata.

**Why one Python image for three services?**
The image is small (~200MB) and shared. Different `command:` per compose service. Versioning + cache reuse is simpler. Real microservices justify separate images organizationally; here, they don't.

---

## What's intentionally not in v1

- **Real auth.** Single shared bearer token via env var. Multi-user / RBAC would need a real identity story.
- **Apply-by-pgcoach.** Accepted recommendations are not auto-applied to the target. v1 expects an engineer to run the DDL during a maintenance window.
- **Query rewrites.** Only missing-index proposals for v1. Joins, predicates, and CTE restructuring are a bigger surface.
- **Multi-database fan-out.** Schema supports multiple `monitored_databases` rows but the worker watches one.
- **Slack/email alerts.** SSE only. Easy to add.
- **An "actually run the scan now" button.** The worker polls on a fixed schedule. The button in v1 returns a message saying so.

---

## CI

GitHub Actions runs on every push:

- `ruff check` over `pgcoach/` and `tests/`
- `pytest` unit + smoke tests
- `next build` against the dashboard

See `.github/workflows/ci.yml`.

---

## License

MIT.
