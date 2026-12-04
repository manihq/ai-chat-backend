"""A small in-memory limit on failed logins, to slow down password guessing.

It lives in the process, so with several workers each one counts separately and
a restart forgets everything. That's fine for a single small server; behind a load
balancer you'd keep the counts in Redis instead.
"""

import math
import threading
import time
from collections import deque
from collections.abc import Callable

from app.config import get_settings


class LoginRateLimiter:
    def __init__(self, max_failures: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self._max_failures = max_failures
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> int | None:
        """Seconds until `key` may try again, or None if it isn't blocked."""
        with self._lock:
            attempts = self._recent(key)
            if len(attempts) < self._max_failures:
                return None
            return max(1, math.ceil(attempts[0] + self._window - self._clock()))

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._recent(key)
            self._failures.setdefault(key, deque()).append(self._clock())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def _recent(self, key: str) -> deque[float]:
        attempts = self._failures.get(key)
        if attempts is None:
            return deque()
        cutoff = self._clock() - self._window
        while attempts and attempts[0] <= cutoff:
            attempts.popleft()
        if not attempts:
            # Don't keep an empty entry around for every email anyone ever typed.
            del self._failures[key]
        return attempts


_limiter: LoginRateLimiter | None = None


def get_login_limiter() -> LoginRateLimiter:
    """FastAPI dependency. Tests override it to get a fresh limiter each time."""
    global _limiter
    if _limiter is None:
        settings = get_settings()
        _limiter = LoginRateLimiter(settings.login_max_failures, settings.login_window_seconds)
    return _limiter
