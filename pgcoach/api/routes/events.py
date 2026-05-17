"""Server-Sent Events feed for the dashboard.

Why SSE over WebSocket: this is one-way (server -> browser), reconnection is
free, and curl can read it for debugging. Costs less to operate, simpler code.
"""

import asyncio

import orjson
from fastapi import APIRouter, Depends, Request
from sse_starlette.sse import EventSourceResponse

from pgcoach.api.deps import get_event_bus
from pgcoach.core.events import EventBus

router = APIRouter(prefix="/api/events", tags=["events"])

# v1: SSE endpoint is unauthenticated for simplicity (EventSource API can't set
# Authorization headers from the browser). Token-on-querystring would be the
# upgrade — flagged in the README.


@router.get("/stream")
async def stream(
    request: Request,
    bus: EventBus = Depends(get_event_bus),
):
    async def event_generator():
        # heartbeat task so reverse proxies don't close the connection
        async for envelope in bus.subscribe():
            if await request.is_disconnected():
                break
            yield {
                "event": envelope["type"],
                "data": orjson.dumps(envelope["payload"]).decode("utf-8"),
            }

    return EventSourceResponse(event_generator(), ping=15)
