"""Simple in-memory rate limits so a public demo cannot burn the free API quota.

Per session: a minimum gap between questions and a maximum per session.
Whole app: a daily cap shared by everyone (resets at local midnight).
In-memory means limits reset when the server restarts; enough for an MVP demo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from threading import Lock

MIN_SECONDS_BETWEEN = 4.0
MAX_PER_SESSION = 25
MAX_PER_DAY = 300


@dataclass
class SessionLimiter:
    last_at: float | None = None
    count: int = 0

    def check(self, now: float) -> str | None:
        """Return a user-facing reason if blocked, else None (and record the request)."""
        if self.count >= MAX_PER_SESSION:
            return f"This session has reached {MAX_PER_SESSION} questions. Refresh the page to start a new one."
        if self.last_at is not None and now - self.last_at < MIN_SECONDS_BETWEEN:
            return "Please wait a few seconds before asking the next question."
        self.last_at, self.count = now, self.count + 1
        return None


@dataclass
class DailyLimiter:
    day: date = field(default_factory=date.today)
    count: int = 0
    _lock: Lock = field(default_factory=Lock, repr=False)

    def check(self, today: date) -> str | None:
        with self._lock:
            if today != self.day:
                self.day, self.count = today, 0
            if self.count >= MAX_PER_DAY:
                return "The demo has reached today's question limit. Please try again tomorrow."
            self.count += 1
            return None
