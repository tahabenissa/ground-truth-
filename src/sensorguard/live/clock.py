"""The shared simulated clock, owned by the base station."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date, timedelta

from .contract import DEMO_END, DEMO_START, day_to_ts


class SimClock:
    """Moves one day every 1/days_per_second seconds, only while at least one station is online."""

    def __init__(self, start: str = DEMO_START, end: str = DEMO_END, days_per_second: float = 1.0,
                 day: str | None = None, monotonic: Callable[[], float] = time.monotonic):
        if days_per_second <= 0:
            raise ValueError("days_per_second must be positive")
        self.start, self.end = date.fromisoformat(start), date.fromisoformat(end)
        self.current = date.fromisoformat(day) if day else self.start
        if not self.start <= self.current <= self.end:
            raise ValueError(f"day {self.current} is outside the run {start} to {end}")
        self.days_per_second = days_per_second
        self.running = False
        self.paused = False         # set by the presenter, to explain an attack while the days stand still
        self._told_paused = False   # the pause value the last update() reported, so a pause alone is published too
        self._monotonic = monotonic
        self._last: float | None = None

    @property
    def day(self) -> str:
        return self.current.isoformat()

    @property
    def finished(self) -> bool:
        return self.current >= self.end

    def reset(self) -> None:
        self.current = self.start
        self.running = False
        self.paused = False
        self._told_paused = False
        self._last = None

    def timestamp(self) -> int:
        return day_to_ts(self.day)

    def update(self, any_online: bool) -> bool:
        """Advance if it is time. Returns True if the day, the running state or the pause changed."""
        was = (self.current, self.running, self._told_paused)
        self._told_paused = self.paused
        self.running = any_online and not self.finished and not self.paused
        if not self.running:
            self._last = None
            return was != (self.current, self.running, self.paused)

        now = self._monotonic()
        if self._last is None:
            self._last = now
        period = 1.0 / self.days_per_second
        while now - self._last >= period and self.current < self.end:
            self.current += timedelta(days=1)
            self._last += period
        self.running = not self.finished
        return was != (self.current, self.running, self.paused)

    def as_dict(self) -> dict:
        return {"day": self.day, "running": self.running, "finished": self.finished, "paused": self.paused,
                "start": self.start.isoformat(), "end": self.end.isoformat(),
                "days_per_second": self.days_per_second}
