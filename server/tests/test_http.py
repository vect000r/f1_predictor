import logging

import httpx
import pytest

from predictor.sources.http import (
    ApiClient,
    RateLimiter,
    SourceRequestError,
    SourceResponseError,
    SourceUnavailableError,
    Window,
)

SECRET_BODY = "secret-body-text"
SECRET_PARAM = "secret-param-value"
SECRET_HEADER = "secret-header-value"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def build_client(responses, clock, max_attempts=3):
    requests: list[httpx.Request] = []
    pending = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        item = pending.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    client = ApiClient(
        source="jolpica",
        base_url="https://example.test/api",
        user_agent="TestAgent/1.0",
        timeout=5,
        max_attempts=max_attempts,
        rate_limiter=RateLimiter([Window(1000, 1)], clock=clock.time, sleep=clock.sleep),
        transport=httpx.MockTransport(handler),
        sleep=clock.sleep,
        jitter=lambda: 0.5,
    )
    return client, requests


def test_rate_limiter_allows_requests_within_the_window_without_waiting():
    clock = FakeClock()
    limiter = RateLimiter([Window(3, 1)], clock=clock.time, sleep=clock.sleep)

    for _ in range(3):
        limiter.acquire()

    assert clock.sleeps == []


def test_rate_limiter_makes_the_next_request_wait_for_the_window_to_slide():
    clock = FakeClock()
    limiter = RateLimiter([Window(2, 10)], clock=clock.time, sleep=clock.sleep)
    limiter.acquire()
    clock.now += 4
    limiter.acquire()

    limiter.acquire()

    assert clock.sleeps == [pytest.approx(6)]


def test_rate_limiter_combines_windows():
    clock = FakeClock()
    limiter = RateLimiter([Window(2, 1), Window(3, 3600)], clock=clock.time, sleep=clock.sleep)
    for _ in range(3):
        limiter.acquire()
    clock.sleeps.clear()
    clock.now += 2

    limiter.acquire()

    assert clock.sleeps == [pytest.approx(3597)]


def test_successful_request_returns_json_and_sends_headers_and_params():
    client, requests = build_client([httpx.Response(200, json={"ok": True})], FakeClock())

    assert client.get_json("/2026.json", {"limit": 5}) == {"ok": True}

    assert str(requests[0].url) == "https://example.test/api/2026.json?limit=5"
    assert requests[0].headers["User-Agent"] == "TestAgent/1.0"
    assert requests[0].headers["Accept"] == "application/json"


def test_server_errors_are_retried_with_growing_backoff():
    clock = FakeClock()
    responses = [httpx.Response(503), httpx.Response(502), httpx.Response(200, json=[1])]
    client, requests = build_client(responses, clock)

    assert client.get_json("/races") == [1]

    assert len(requests) == 3
    assert clock.sleeps == [pytest.approx(1.25), pytest.approx(2.25)]


@pytest.mark.parametrize(
    ("retry_after", "expected_sleep"),
    [
        ("7", 7.0),
        ("999", 60.0),
        ("Wed, 21 Oct 2026 07:28:00 GMT", 1.25),
        ("²".encode(), 1.25),
    ],
)
def test_retry_after_header_controls_the_wait(retry_after, expected_sleep):
    clock = FakeClock()
    responses = [
        httpx.Response(429, headers={"Retry-After": retry_after}),
        httpx.Response(200, json={}),
    ]
    client, _ = build_client(responses, clock)

    client.get_json("/races")

    assert clock.sleeps == [pytest.approx(expected_sleep)]


@pytest.mark.parametrize(("max_requests", "seconds"), [(0, 1), (1, 0), (-1, 1)])
def test_window_rejects_invalid_sizes(max_requests, seconds):
    with pytest.raises(ValueError):
        Window(max_requests, seconds)


def test_client_rejects_zero_attempts():
    with pytest.raises(ValueError):
        build_client([], FakeClock(), max_attempts=0)


@pytest.mark.parametrize("status", [500, 522, 524])
def test_every_server_error_is_retried_then_raises_unavailable(status):
    clock = FakeClock()
    client, requests = build_client([httpx.Response(status, text=SECRET_BODY)] * 3, clock)

    with pytest.raises(SourceUnavailableError) as error:
        client.get_json("/races")

    assert len(requests) == 3
    assert len(clock.sleeps) == 2
    assert str(status) in str(error.value)
    assert SECRET_BODY not in str(error.value)


@pytest.mark.parametrize("status", [501, 505])
def test_permanent_server_errors_are_not_retried(status):
    client, requests = build_client([httpx.Response(status)], FakeClock())

    with pytest.raises(SourceUnavailableError) as error:
        client.get_json("/races")

    assert len(requests) == 1
    assert str(status) in str(error.value)


def test_decoding_errors_raise_response_error_without_retrying():
    client, requests = build_client([httpx.DecodingError("bad gzip")], FakeClock())

    with pytest.raises(SourceResponseError) as error:
        client.get_json("/races")

    assert len(requests) == 1
    assert "bad gzip" not in str(error.value)


def test_decoding_failure_logs_one_attempt_line_without_sensitive_values(caplog):
    client, requests = build_client([httpx.DecodingError(SECRET_BODY)], FakeClock())
    client._client.headers["X-Secret-Header"] = SECRET_HEADER

    with caplog.at_level(logging.INFO), pytest.raises(SourceResponseError):
        client.get_json("/races", {"season": 2031, "limit": SECRET_PARAM})

    assert len(requests) == 1
    assert caplog.messages == ["source=jolpica path=/races outcome=DecodingError attempt=1"]
    assert {record.levelno for record in caplog.records} == {logging.INFO}
    logged = caplog.text.lower()
    for forbidden in ("2031", "limit", SECRET_PARAM, "x-secret-header", SECRET_HEADER, SECRET_BODY):
        assert forbidden.lower() not in logged


def test_exhausted_retries_raise_unavailable_without_leaking_the_body():
    clock = FakeClock()
    responses = [httpx.Response(503, text=SECRET_BODY) for _ in range(3)]
    client, requests = build_client(responses, clock)

    with pytest.raises(SourceUnavailableError) as error:
        client.get_json("/races", {"token": SECRET_PARAM})

    assert len(requests) == 3
    assert len(clock.sleeps) == 2
    assert error.value.source == "jolpica"
    assert "jolpica" in str(error.value)
    assert "/races" in str(error.value)
    assert "503" in str(error.value)
    assert SECRET_BODY not in str(error.value)
    assert SECRET_PARAM not in str(error.value)


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("slow"), httpx.ConnectError("down")])
def test_timeouts_and_transport_errors_are_retried(failure):
    client, requests = build_client([failure, httpx.Response(200, json={"ok": 1})], FakeClock())

    assert client.get_json("/races") == {"ok": 1}

    assert len(requests) == 2


def test_not_found_returns_none_without_retrying():
    client, requests = build_client([httpx.Response(404)], FakeClock())

    assert client.get_json("/missing") is None
    assert len(requests) == 1


@pytest.mark.parametrize("status", [400, 302])
def test_other_unsuccessful_statuses_raise_request_error_without_retrying(status):
    response = httpx.Response(status, text=SECRET_BODY, headers={"Location": "https://other.test"})
    client, requests = build_client([response], FakeClock())

    with pytest.raises(SourceRequestError) as error:
        client.get_json("/races")

    assert len(requests) == 1
    assert str(status) in str(error.value)
    assert SECRET_BODY not in str(error.value)


def test_invalid_json_raises_response_error_without_leaking_the_body():
    client, _ = build_client([httpx.Response(200, text=SECRET_BODY)], FakeClock())

    with pytest.raises(SourceResponseError) as error:
        client.get_json("/races")

    assert SECRET_BODY not in str(error.value)


def test_each_attempt_logs_one_info_line_without_sensitive_values(caplog):
    responses = [
        httpx.Response(503, headers={"X-Secret": SECRET_HEADER}),
        httpx.ReadTimeout("slow"),
        httpx.Response(200, json={}),
    ]
    client, _ = build_client(responses, FakeClock())

    with caplog.at_level(logging.INFO):
        client.get_json("/races", {"token": SECRET_PARAM})

    assert caplog.messages == [
        "source=jolpica path=/races outcome=503 attempt=1",
        "source=jolpica path=/races outcome=ReadTimeout attempt=2",
        "source=jolpica path=/races outcome=200 attempt=3",
    ]
    assert {record.levelno for record in caplog.records} == {logging.INFO}


def test_context_manager_closes_the_client():
    client, _ = build_client([], FakeClock())

    with client as entered:
        assert entered is client

    assert client._client.is_closed
