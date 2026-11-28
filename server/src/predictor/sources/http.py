import logging
import random
import threading
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Self

import httpx

logger = logging.getLogger(__name__)

TOO_MANY_REQUESTS = 429
SERVER_ERROR = 500
PERMANENT_SERVER_ERRORS = frozenset({501, 505})
MAX_RETRY_AFTER_SECONDS = 60.0
MAX_BACKOFF_SECONDS = 30.0
JITTER_SPAN_SECONDS = 0.5
NOT_FOUND = 404
QUIET_LOGGER_NAMES = ("httpx", "httpcore")


class SourceError(Exception):
    def __init__(self, source: str, message: str) -> None:
        super().__init__(message)
        self.source = source


class SourceUnavailableError(SourceError):
    pass


class SourceRequestError(SourceError):
    pass


class SourceResponseError(SourceError):
    pass


@dataclass(frozen=True)
class Window:
    max_requests: int
    seconds: float

    def __post_init__(self) -> None:
        if self.max_requests < 1 or self.seconds <= 0:
            raise ValueError("a rate limit window needs a positive size and duration")


class RateLimiter:
    def __init__(
        self,
        windows: Iterable[Window],
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._windows = tuple(windows)
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._request_times: list[deque[float]] = [deque() for _ in self._windows]

    def acquire(self) -> None:
        with self._lock:
            while (wait := self._required_wait(self._clock())) > 0:
                self._sleep(wait)
            now = self._clock()
            for request_times in self._request_times:
                request_times.append(now)

    def _required_wait(self, now: float) -> float:
        wait = 0.0
        for window, request_times in zip(self._windows, self._request_times, strict=True):
            while request_times and request_times[0] <= now - window.seconds:
                request_times.popleft()
            if len(request_times) >= window.max_requests:
                wait = max(wait, request_times[0] + window.seconds - now)
        return wait


class ApiClient:
    def __init__(
        self,
        source: str,
        base_url: str,
        user_agent: str,
        timeout: float,
        max_attempts: int,
        rate_limiter: RateLimiter,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        for name in QUIET_LOGGER_NAMES:
            logging.getLogger(name).setLevel(logging.WARNING)
        self._source = source
        self._max_attempts = max_attempts
        self._rate_limiter = rate_limiter
        self._sleep = sleep
        self._jitter = jitter
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            follow_redirects=False,
            transport=transport,
        )

    def get_json(self, path: str, params: Mapping[str, str | int] | None = None) -> Any | None:
        response = None
        for attempt in range(1, self._max_attempts + 1):
            self._rate_limiter.acquire()
            try:
                response, outcome = self._send(path, params)
            except httpx.DecodingError as error:
                self._log_attempt(path, type(error).__name__, attempt)
                raise SourceResponseError(
                    self._source, f"{self._source} returned an undecodable body for {path}"
                ) from None
            self._log_attempt(path, outcome, attempt)
            if not self._is_retryable(response):
                return self._parse(path, response, attempt)
            if attempt < self._max_attempts:
                self._sleep(self._backoff_seconds(attempt, response))
        message = self._unavailable_message(path, response, self._max_attempts)
        raise SourceUnavailableError(self._source, message)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _send(
        self, path: str, params: Mapping[str, str | int] | None
    ) -> tuple[httpx.Response | None, str]:
        try:
            response = self._client.get(path, params=params)
        except (httpx.TimeoutException, httpx.TransportError) as error:
            return None, type(error).__name__
        return response, str(response.status_code)

    def _log_attempt(self, path: str, outcome: str, attempt: int) -> None:
        logger.info("source=%s path=%s outcome=%s attempt=%d", self._source, path, outcome, attempt)

    @staticmethod
    def _is_retryable(response: httpx.Response | None) -> bool:
        if response is None:
            return True
        status = response.status_code
        if status == TOO_MANY_REQUESTS:
            return True
        return status >= SERVER_ERROR and status not in PERMANENT_SERVER_ERRORS

    def _backoff_seconds(self, attempt: int, response: httpx.Response | None) -> float:
        retry_after = response.headers.get("Retry-After", "") if response is not None else ""
        if retry_after.isascii() and retry_after.isdigit():
            return min(float(retry_after), MAX_RETRY_AFTER_SECONDS)
        return min(2 ** (attempt - 1), MAX_BACKOFF_SECONDS) + self._jitter() * JITTER_SPAN_SECONDS

    def _parse(self, path: str, response: httpx.Response, attempts: int) -> Any | None:
        if response.status_code == NOT_FOUND:
            return None
        if response.status_code >= SERVER_ERROR:
            message = self._unavailable_message(path, response, attempts)
            raise SourceUnavailableError(self._source, message)
        if not response.is_success:
            raise SourceRequestError(
                self._source,
                f"{self._source} rejected {path} with status {response.status_code}",
            )
        try:
            return response.json()
        except ValueError:
            raise SourceResponseError(
                self._source, f"{self._source} returned invalid JSON for {path}"
            ) from None

    def _unavailable_message(
        self, path: str, response: httpx.Response | None, attempts: int
    ) -> str:
        status = f", last status {response.status_code}" if response is not None else ""
        return f"{self._source} unavailable for {path} (attempts: {attempts}{status})"
