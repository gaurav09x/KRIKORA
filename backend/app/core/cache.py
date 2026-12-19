"""Small in-process TTL cache for high-traffic read endpoints."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from typing import Any, Callable

from app.core.config import get_settings


class TTLCache:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> tuple[bool, Any]:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return False, None
            expires, value = entry
            if expires < time.time():
                self._data.pop(key, None)
                return False, None
            return True, value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl = ttl if ttl is not None else get_settings().cache_ttl_seconds
        if ttl <= 0:
            return
        with self._lock:
            if len(self._data) > 2000:
                now = time.time()
                self._data = {k: v for k, v in self._data.items() if v[0] > now}
            self._data[key] = (time.time() + ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


response_cache = TTLCache()


def cache_key(prefix: str, *args: Any, **kwargs: Any) -> str:
    payload = json.dumps({"a": [str(a) for a in args], "k": {k: str(v) for k, v in sorted(kwargs.items())}}, sort_keys=True)
    digest = hashlib.sha256(payload.encode()).hexdigest()[:24]
    return f"{prefix}:{digest}"


def cached_call(prefix: str, args: tuple, kwargs: dict, fn: Callable[[], Any]) -> tuple[Any, bool]:
    key = cache_key(prefix, *args, **kwargs)
    hit, value = response_cache.get(key)
    if hit:
        return value, True
    value = fn()
    response_cache.set(key, value)
    return value, False
