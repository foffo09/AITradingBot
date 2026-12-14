"""Sliding-window request limits for the local service (one user, one process): stops runaway loops and
password guessing against the MT5 login, never needed for normal use of the screen."""
from __future__ import annotations

from collections import deque
import math
import threading
import time


class RateLimiter:
    def __init__(self, limit: int, window_s: float, clock=time.monotonic):
        if limit < 1 or window_s <= 0:
            raise ValueError('A positive limit and window are required.')
        self.limit, self.window_s, self._clock = limit, window_s, clock
        self._hits: deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self) -> int:
        """0 if the request may proceed, else the seconds to wait before retrying."""
        with self._lock:
            now = self._clock()
            while self._hits and self._hits[0] <= now - self.window_s:
                self._hits.popleft()
            if len(self._hits) >= self.limit:
                return max(1, math.ceil(self._hits[0] + self.window_s - now))
            self._hits.append(now)
            return 0


# path prefix -> (requests, seconds). Longest matching prefix wins.
LIMITS = {
    '/api/v1/connections/mt5/login': (5, 300.0),
    '/api/v1/connections/': (10, 60.0),
    '/api/v1/session': (30, 60.0),
    '/api/': (600, 60.0),
}


def limiters():
    return {prefix: RateLimiter(*limit) for prefix, limit in LIMITS.items()}


def match(table, path):
    for prefix in sorted(table, key=len, reverse=True):
        if path.startswith(prefix):
            return table[prefix]
    return None
