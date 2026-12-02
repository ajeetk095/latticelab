"""Tiny thread-safe TTL cache for network calls (no Streamlit dependency -> unit-testable).

Why not ``st.cache_data``?  It caches *whatever* the function returns, so one transient network failure
(a "no data" result or a demo fallback) would be served for the whole TTL.  Here the TTL can depend on the
result, so failures are cached for seconds, successes for minutes.  Cached values are shared, so treat them
as read-only (copy a DataFrame before mutating it).
"""
from __future__ import annotations

import functools
import threading
import time
from collections import OrderedDict
from typing import Any, Callable


def ttl_cache(ttl: float | Callable[[Any], float], maxsize: int = 128):
    """Decorator. ``ttl`` is seconds, or ``f(result) -> seconds`` (0 = do not cache this result)."""

    def deco(fn):
        store: OrderedDict = OrderedDict()
        lock = threading.RLock()

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            key = (args, tuple(sorted(kwargs.items())))
            now = time.monotonic()
            with lock:
                hit = store.get(key)
                if hit is not None and hit[0] > now:
                    store.move_to_end(key)
                    return hit[1]
            result = fn(*args, **kwargs)
            seconds = ttl(result) if callable(ttl) else ttl
            if seconds and seconds > 0:
                with lock:
                    store[key] = (time.monotonic() + seconds, result)
                    store.move_to_end(key)
                    while len(store) > maxsize:
                        store.popitem(last=False)
            return result

        def clear():
            with lock:
                store.clear()

        wrapper.clear = clear                      # same name as st.cache_data's API
        wrapper.cache_size = lambda: len(store)
        return wrapper

    return deco
