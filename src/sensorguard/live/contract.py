"""What the sensors and the base station agree on (plan, section 15)."""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from sensorguard.trust import record as rec


@dataclass(frozen=True)
class Station:
    id: int
    slug: str
    name: str
    latitude: float
    longitude: float


# Kansas Mesonet coordinates (results/neighbours/kansas_mesonet_stations.csv).
STATIONS: tuple[Station, ...] = (
    Station(1, "manhattan", "Manhattan", 39.20857, -96.59169),
    Station(2, "rocky-ford", "Rocky Ford", 39.23164, -96.58049),
    Station(3, "ashland", "Ashland Bottoms", 39.125773, -96.63653),
    Station(4, "rock-springs", "Rock Springs", 38.866853, -96.902869),
    Station(5, "clay", "Clay", 39.41796, -97.13977),
)
BY_SLUG = {s.slug: s for s in STATIONS}
BY_ID = {s.id: s for s in STATIONS}

# Status byte of a heartbeat record.
ALIVE = 0
GOODBYE = 1

HEARTBEAT_EVERY_S = 1.0
OFFLINE_AFTER_S = 3.0

# The certificates must cover the replayed readings (2021-2024) and the live heartbeats (up to the event).
CERT_VALID_FROM = int(datetime(2021, 1, 1, tzinfo=timezone.utc).timestamp())
CERT_VALID_TO = int(datetime(2027, 1, 31, tzinfo=timezone.utc).timestamp())

# The five values of a reading, in the order they are packed (same names as data/clean_2021_2024).
VARIABLES = ("temp_c", "rh_pct", "wind_ms", "precip_mm", "solar_mj_m2")

# The base station knows the past up to the day before DEMO_START. The sensors hold DEMO_START to DEMO_END.
# 15 June: a real cold front reaches all five stations about 33 simulated days later (15-18 July 2024).
HISTORY_START = "2021-01-01"
DEMO_START = os.environ.get("DEMO_START", "2024-06-15")     # Gate 2 runs the whole of 2024
DEMO_END = "2024-12-31"
DAY_S = 86_400


def day_to_ts(day: str) -> int:
    """Midnight UTC of a YYYY-MM-DD day, in unix seconds."""
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def ts_to_day(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def encode_reading(values: Sequence[float | None]) -> bytes:
    """Pack five values. In the status byte, bit i set means variable i is missing (it is never invented)."""
    if len(values) != len(VARIABLES):
        raise ValueError(f"a reading has {len(VARIABLES)} values")
    missing = sum(1 << i for i, value in enumerate(values) if value is None)
    return rec.encode_payload([0.0 if value is None else value for value in values], missing)


def decode_reading(payload: bytes) -> list[float | None]:
    """Inverse of encode_reading. Raises MalformedRecord on anything else."""
    values, missing = rec.decode_payload(payload)
    if len(values) != len(VARIABLES) or missing >= 1 << len(VARIABLES):
        raise rec.MalformedRecord("not a five-value reading")
    if any(missing >> i & 1 and value != 0 for i, value in enumerate(values)):
        raise rec.MalformedRecord("a missing value must be packed as zero")
    return [None if missing >> i & 1 else value for i, value in enumerate(values)]
