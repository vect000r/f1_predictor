import asyncio
import contextlib
import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


class SyncScheduler:
    def __init__(
        self,
        run_cycle: Callable[[], object],
        interval_seconds: float,
        startup_delay_seconds: float,
    ) -> None:
        self._run_cycle = run_cycle
        self._interval_seconds = interval_seconds
        self._startup_delay_seconds = startup_delay_seconds
        self._lock = threading.Lock()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    async def _loop(self) -> None:
        await asyncio.sleep(self._startup_delay_seconds)
        while True:
            await asyncio.to_thread(self._run_once)
            await asyncio.sleep(self._interval_seconds)

    def _run_once(self) -> None:
        if not self._lock.acquire(blocking=False):
            logger.info("sync cycle skipped: previous cycle still running")
            return
        try:
            self._run_cycle()
        except Exception as error:
            logger.warning("sync cycle failed: %s", type(error).__name__)
        finally:
            self._lock.release()
