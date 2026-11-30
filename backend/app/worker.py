"""Standalone Multi-Worker PDF Processing Loop (`python -m app.worker`)."""

import asyncio
import os
import signal

from app.core.logging import logger
from app.services.job_service import JobService


async def run_worker_loop(poll_interval: float = 0.5) -> None:
    service = JobService()
    worker_id = f"worker-{os.getpid()}"
    stop_event = asyncio.Event()

    def _handle_stop(*_: object) -> None:
        logger.info("Worker %s received shutdown signal.", worker_id)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_stop)
        except Exception:
            pass

    logger.info("Startup-PDF worker %s started.", worker_id)
    while not stop_event.is_set():
        processed = await service.run_worker_once(worker_id=worker_id)
        if not processed:
            await asyncio.sleep(poll_interval)


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
