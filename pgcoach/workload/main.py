"""Workload generator: fires queries against target-db at a steady RPS.

Connects as a superuser (postgres) because pgcoach_reader is read-only and
some templates would otherwise be redundant. In v1 we run all-SELECTs anyway,
but using a separate role keeps the reader role clearly scoped.
"""

import asyncio
import random
import signal
import time

import psycopg

from pgcoach.core.config import get_settings
from pgcoach.core.logging import configure_logging, get_logger
from pgcoach.workload.queries import pick

log = get_logger(__name__)


def _superuser_dsn(s) -> str:
    # Use postgres superuser for the workload — it can write if templates expand later.
    return (
        f"postgresql://postgres:postgres"
        f"@{s.target_db_host}:{s.target_db_port}/{s.target_db_name}"
    )


async def _fire_one(dsn: str) -> None:
    sql = pick()
    loop = asyncio.get_running_loop()

    def _run() -> None:
        with psycopg.connect(dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                cur.fetchall()

    try:
        await loop.run_in_executor(None, _run)
    except Exception as exc:
        log.warning("workload_query_failed", error=str(exc))


async def _main() -> None:
    configure_logging()
    settings = get_settings()
    dsn = _superuser_dsn(settings)
    interval = 1.0 / max(settings.workload_rps, 0.1)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass

    log.info("workload_starting", rps=settings.workload_rps)

    next_tick = time.monotonic()
    while not stop.is_set():
        await _fire_one(dsn)
        next_tick += interval
        # add tiny jitter so we don't lock-step with poller
        next_tick += random.uniform(-interval * 0.1, interval * 0.1)
        delay = next_tick - time.monotonic()
        if delay > 0:
            try:
                await asyncio.wait_for(stop.wait(), timeout=delay)
            except asyncio.TimeoutError:
                pass
        else:
            # we're behind schedule; skip catching up
            next_tick = time.monotonic()

    log.info("workload_stopping")


def run() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    run()
