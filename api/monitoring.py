"""Small, privacy-conscious in-process API request metrics.

Only route, status code, count, and aggregate latency are retained. Request
payloads, identifiers, addresses, and other user data are never logged here.
"""
from collections import defaultdict
from threading import Lock


class RequestMetrics:
    def __init__(self):
        self._lock = Lock()
        self._counts = defaultdict(int)
        self._duration_total = defaultdict(float)
        self._duration_max = defaultdict(float)

    def observe(self, route: str, status_code: int, duration_seconds: float) -> None:
        key = f"{route}|{status_code}"
        with self._lock:
            self._counts[key] += 1
            self._duration_total[key] += max(0.0, duration_seconds)
            self._duration_max[key] = max(self._duration_max[key], duration_seconds)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                key: {
                    "requests": count,
                    "duration_seconds_total": round(self._duration_total[key], 6),
                    "duration_seconds_max": round(self._duration_max[key], 6),
                }
                for key, count in sorted(self._counts.items())
            }


request_metrics = RequestMetrics()
