from __future__ import annotations

import threading
from collections import Counter


class ServerMetrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.copilot_connections = 0
        self.counters: Counter[str] = Counter()

    def inc(self, name: str, delta: int = 1) -> None:
        with self._lock:
            self.counters[name] += delta

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "copilot_connections": self.copilot_connections,
                "counters": dict(self.counters),
                "executors": {},
            }


metrics = ServerMetrics()
