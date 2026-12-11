import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from predictor.inference.cache import DEFAULT_CAPACITY, LruCache


def counting(calls, value):
    def compute():
        calls.append(value)
        return value

    return compute


def test_a_value_is_computed_once_per_key():
    cache, calls = LruCache(), []

    first = cache.get_or_compute(("tag", 1), counting(calls, "a"))
    second = cache.get_or_compute(("tag", 1), counting(calls, "b"))

    assert (first, second, calls) == ("a", "a", ["a"])


def test_the_least_recently_used_value_is_dropped():
    cache, calls = LruCache(capacity=2), []
    cache.get_or_compute("a", counting(calls, "a"))
    cache.get_or_compute("b", counting(calls, "b"))
    cache.get_or_compute("a", counting(calls, "a"))
    cache.get_or_compute("c", counting(calls, "c"))

    cache.get_or_compute("a", counting(calls, "a"))
    cache.get_or_compute("b", counting(calls, "b"))

    assert calls == ["a", "b", "c", "b"]


def test_the_default_capacity_is_never_exceeded():
    cache = LruCache()

    for number in range(DEFAULT_CAPACITY + 10):
        cache.get_or_compute(number, lambda: None)

    assert (DEFAULT_CAPACITY, len(cache)) == (64, 64)


def test_concurrent_requests_for_one_key_compute_once():
    cache, calls = LruCache(), []
    started, release = threading.Event(), threading.Event()

    def slow():
        calls.append("a")
        started.set()
        release.wait(timeout=5)
        return "a"

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(cache.get_or_compute, "key", slow)
        started.wait(timeout=5)
        second = pool.submit(cache.get_or_compute, "key", slow)
        with pytest.raises(TimeoutError):
            second.result(timeout=0.2)
        release.set()

    assert (first.result(), second.result(), calls) == ("a", "a", ["a"])


def test_a_failed_computation_can_be_retried():
    cache = LruCache()

    def broken():
        raise RuntimeError

    with pytest.raises(RuntimeError):
        cache.get_or_compute("key", broken)

    assert cache.get_or_compute("key", lambda: "a") == "a"
