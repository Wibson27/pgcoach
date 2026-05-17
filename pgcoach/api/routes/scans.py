"""Manual scan trigger.

The worker runs on a fixed interval. This endpoint lets the dashboard force
an immediate run by publishing a Redis event the worker doesn't currently
listen for — v1 just returns "queued" and the next scheduled tick will do it.
For a real "run now" we'd switch the worker to listen on a Redis channel.
"""

from fastapi import APIRouter, Depends

from pgcoach.api.deps import require_token
from pgcoach.core.schemas import ScanResponse

router = APIRouter(prefix="/api/scan", tags=["scan"], dependencies=[Depends(require_token)])


@router.post("/run", response_model=ScanResponse)
async def trigger_scan() -> ScanResponse:
    return ScanResponse(
        triggered=False,
        message=(
            "v1 worker polls on a fixed interval. "
            "Next scan within the configured PGCOACH_POLL_INTERVAL_SECONDS."
        ),
    )
