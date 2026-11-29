"""Who is alive? Only a verified heartbeat can turn a station online."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .contract import OFFLINE_AFTER_S, Station


@dataclass
class StationPresence:
    station: Station
    online: bool = False
    since: float | None = None      # wall-clock time of the last change, None if never seen
    reason: str = "never_seen"
    last_heartbeat: float = 0.0     # monotonic clock


class Presence:
    def __init__(self, stations: Iterable[Station], timeout: float = OFFLINE_AFTER_S,
                 monotonic: Callable[[], float] = time.monotonic, wall: Callable[[], float] = time.time):
        self.timeout = timeout
        self._monotonic = monotonic
        self._wall = wall
        self._stations = {s.id: StationPresence(s) for s in stations}

    def _set(self, item: StationPresence, online: bool, reason: str) -> dict | None:
        if item.online == online:
            return None
        item.online, item.reason, item.since = online, reason, self._wall()
        return self.as_event(item)

    def alive(self, sensor_id: int) -> dict | None:
        """A verified heartbeat arrived. Returns an event if the station just came online."""
        item = self._stations[sensor_id]
        item.last_heartbeat = self._monotonic()
        return self._set(item, True, "heartbeat")

    def goodbye(self, sensor_id: int) -> dict | None:
        """A verified goodbye arrived: offline at once."""
        return self._set(self._stations[sensor_id], False, "goodbye")

    def expire(self) -> list[dict]:
        """Turn offline every station that has been silent for too long."""
        now = self._monotonic()
        events = []
        for item in self._stations.values():
            if item.online and now - item.last_heartbeat > self.timeout:
                events.append(self._set(item, False, "silence"))
        return events

    def refresh_online(self) -> None:
        """After a pause of the server, an online station gets a fresh silence timer."""
        now = self._monotonic()
        for item in self._stations.values():
            if item.online:
                item.last_heartbeat = now

    def snapshot(self) -> list[dict]:
        return [self.as_event(item) for item in self._stations.values()]

    @staticmethod
    def as_event(item: StationPresence) -> dict:
        # trust and band stay empty until the detection stage: no invented score is shown.
        return {
            "type": "station",
            "station": item.station.slug,
            "name": item.station.name,
            "latitude": item.station.latitude,
            "longitude": item.station.longitude,
            "online": item.online,
            "since": item.since,
            "reason": item.reason,
            "trust": None,
            "band": None,
        }
