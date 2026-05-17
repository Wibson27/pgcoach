"""Worker entrypoint: schedule polling + drive the agent queue."""

import asyncio
import signal

from pgcoach.agent.graph import build_agent_graph, run_agent_for
from pgcoach.core.config import get_settings
from pgcoach.core.events import EventBus
from pgcoach.core.logging import configure_logging, get_logger
from pgcoach.core.target_db import TargetDBClient
from pgcoach.worker.poller import run_one_pass

log = get_logger(__name__)


async def _agent_worker(
    settings, bus, agent_graph, queue: asyncio.Queue, stop: asyncio.Event
) -> None:
    """Drain the agent queue. One concurrent run at a time keeps cost predictable."""
    while not stop.is_set():
        try:
            job = await asyncio.wait_for(queue.get(), timeout=1.0)
        except asyncio.TimeoutError:
            continue
        try:
            await run_agent_for(
                settings=settings,
                bus=bus,
                agent_graph=agent_graph,
                queryid=job["queryid"],
                query_text=job["query_text"],
                plan_id=job["plan_id"],
            )
        except Exception:
            log.exception("agent_run_failed", queryid=job["queryid"])
        finally:
            queue.task_done()


async def _polling_loop(
    settings, target, bus, queue: asyncio.Queue, stop: asyncio.Event
) -> None:
    while not stop.is_set():
        try:
            await run_one_pass(
                settings,
                target,
                bus,
                agent_queue=queue if settings.agent_enabled else None,
            )
        except Exception:
            log.exception("polling_pass_failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.poll_interval_seconds)
        except asyncio.TimeoutError:
            pass


async def _main() -> None:
    configure_logging()
    settings = get_settings()
    target = TargetDBClient(settings)
    bus = EventBus(settings)
    agent_graph = build_agent_graph(settings, target) if settings.agent_enabled else None
    queue: asyncio.Queue = asyncio.Queue(maxsize=100)
    stop = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass  # Windows

    log.info(
        "worker_starting",
        poll_interval=settings.poll_interval_seconds,
        agent=settings.agent_enabled,
    )

    tasks = [asyncio.create_task(_polling_loop(settings, target, bus, queue, stop))]
    if agent_graph is not None:
        tasks.append(
            asyncio.create_task(_agent_worker(settings, bus, agent_graph, queue, stop))
        )

    await stop.wait()
    log.info("worker_stopping")
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await bus.close()


def run() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    run()
