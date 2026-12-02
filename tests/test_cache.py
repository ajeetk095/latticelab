import time

from utils.cache import ttl_cache


def test_success_is_cached_failure_is_short_lived():
    calls = []

    @ttl_cache(lambda r: 0.05 if r is None else 5)
    def f(x):
        calls.append(x)
        return None if x == "bad" else x

    assert f("ok") == "ok" and f("ok") == "ok" and calls.count("ok") == 1
    f("bad"), f("bad")
    assert calls.count("bad") == 1
    time.sleep(0.08)
    f("bad")
    assert calls.count("bad") == 2            # failure expired quickly -> retried


def test_zero_ttl_never_cached_and_clear_and_lru():
    n = []

    @ttl_cache(lambda r: 0)
    def g(x):
        n.append(x)
        return x
    g(1), g(1)
    assert len(n) == 2

    @ttl_cache(60, maxsize=2)
    def h(x):
        return x
    h(1), h(2), h(3)
    assert h.cache_size() == 2
    h.clear()
    assert h.cache_size() == 0
