"""One field sensor. It only reads, signs and sends; it never judges anything.

Every second it sends a signed heartbeat. Each time the shared clock reaches a new day, it sends that day's signed
reading from its own station file. When Docker stops the container, it sends a signed goodbye.

Settings (environment): STATION (slug), BASE_URL, KEY_FILE, STATE_FILE, DATA_FILE.
"""

from __future__ import annotations

import csv
import http.client
import json
import os
import signal
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from sensorguard.trust import record as rec
from sensorguard.trust.keys import FileSecureElement, SecureElement, sign_record

from .attacks import POWER_FILE, CommandFile, powered_off, sensor_file, sensor_values
from .contract import ALIVE, BY_SLUG, GOODBYE, HEARTBEAT_EVERY_S, VARIABLES, day_to_ts, encode_reading

SEND_TIMEOUT_S = 0.8
CLOCK_EVERY_S = 0.1
LOOP_EVERY_S = 0.02


@dataclass
class Chain:
    """The next sequence number and the hash of the last record of one chain."""

    next_seq: int = 0
    prev_hash: bytes = rec.ZERO_HASH

    def as_dict(self) -> dict:
        return {"next_seq": self.next_seq, "prev_hash": self.prev_hash.hex()}

    @classmethod
    def from_dict(cls, saved: dict | None) -> "Chain":
        return cls(saved["next_seq"], bytes.fromhex(saved["prev_hash"])) if saved else cls()


class SensorState:
    """Survives a container restart, so a restarted sensor never reuses a sequence number."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        saved = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.heartbeat = Chain.from_dict(saved.get("heartbeat"))
        self.reading = Chain.from_dict(saved.get("reading"))
        self.last_day: str | None = saved.get("last_day")
        self.run: int | None = saved.get("run")

    def save(self) -> None:
        """Atomic write: after a crash the file holds the old state or the new one, never half of one."""
        data = {"heartbeat": self.heartbeat.as_dict(), "reading": self.reading.as_dict(), "last_day": self.last_day,
                "run": self.run}
        temporary = self.path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(data, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, self.path)


def _signed(key: SecureElement, sensor_id: int, chain: Chain, kind: int, payload: bytes, t_obs: int) -> rec.Record:
    return sign_record(key, rec.Record(sensor_id=sensor_id, key_id=0, seq=chain.next_seq, t_obs=t_obs,
                                       prev_hash=chain.prev_hash, payload=payload, type=kind))


def next_heartbeat(key: SecureElement, sensor_id: int, state: SensorState, status: int, now: int) -> bytes:
    """Build and sign one heartbeat. The state is saved before the record can leave the sensor."""
    record = _signed(key, sensor_id, state.heartbeat, rec.HEARTBEAT, rec.encode_payload([], status), now)
    state.heartbeat = Chain(state.heartbeat.next_seq + 1, record.digest())
    state.save()
    return record.encode()


def next_reading(key: SecureElement, sensor_id: int, state: SensorState, day: str,
                 values: list[float | None]) -> bytes:
    """Build and sign one day's reading. The state is saved before the record can leave the sensor."""
    record = _signed(key, sensor_id, state.reading, rec.READING, encode_reading(values), day_to_ts(day))
    state.reading = Chain(state.reading.next_seq + 1, record.digest())
    state.last_day = day
    state.save()
    return record.encode()


def load_station_file(path: str | Path) -> dict[str, list[float | None]]:
    """The sensor's own daily data. An empty cell stays missing."""
    with open(path, newline="", encoding="utf-8") as file:
        return {row["date"]: [float(row[name]) if row[name] != "" else None for name in VARIABLES]
                for row in csv.DictReader(file)}


def send(base_url: str, raw: bytes) -> int | None:
    """POST one record. Returns the HTTP status, or None if the base station cannot be reached."""
    request = urllib.request.Request(f"{base_url.rstrip('/')}/ingest", data=raw, method="POST",
                                     headers={"Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(request, timeout=SEND_TIMEOUT_S) as reply:
            return reply.status
    except urllib.error.HTTPError as error:
        return error.code
    except (OSError, TimeoutError, http.client.HTTPException):
        return None


def read_clock(base_url: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/clock", timeout=SEND_TIMEOUT_S) as reply:
            return json.load(reply)
    except (OSError, TimeoutError, ValueError, http.client.HTTPException):
        return None


def first_day_to_send(last_day: str | None, clock_day: str) -> str:
    """A sensor that was switched off did not measure: it joins the present day, after its last sent day."""
    if last_day is None or last_day < clock_day:
        return clock_day
    return following_day(last_day)


def following_day(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def joined_new_run(state: SensorState, run_id: int | None) -> bool:
    """True if the demo was reset: the sensor starts its days again, and keeps its sequence numbers."""
    if run_id is None or state.run == run_id:
        return False
    was_running = state.run is not None
    state.run = run_id
    if was_running:
        state.last_day = None
    state.save()
    return was_running


def run(slug: str, base_url: str, key_file: str, state_file: str, data_file: str,
        control_dir: str = "/control") -> int:
    station = BY_SLUG[slug]
    key = FileSecureElement.load(key_file)
    state = SensorState(state_file)
    rows = load_station_file(data_file)
    attack = CommandFile(Path(control_dir) / sensor_file(slug))     # only used when this sensor is "hacked" in the demo
    power = CommandFile(Path(control_dir) / POWER_FILE)               # the demo console can switch the sensor off
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())

    print(f"{station.name}: started, {len(rows)} days, next heartbeat {state.heartbeat.next_seq}, "
          f"next reading {state.reading.next_seq}", flush=True)
    last_status: object = "none"
    next_beat = next_clock = 0.0
    pending: bytes | None = None        # a signed reading not yet delivered: re-sent unchanged
    next_day: str | None = None         # while running, every day is delivered in order, even after an outage
    switched_off = False
    while not stop.is_set():
        now = time.monotonic()
        if powered_off(power.current(), slug):
            if not switched_off:            # like stopping the container: a signed goodbye, then silence
                switched_off = True
                status = send(base_url, next_heartbeat(key, station.id, state, GOODBYE, int(time.time())))
                print(f"{station.name}: switched off from the demo console, goodbye answered {status}", flush=True)
                last_status = "off"
            stop.wait(LOOP_EVERY_S)
            continue
        if switched_off:                    # like starting the container again: it joins the present day
            switched_off = False
            next_day, next_beat, next_clock = None, 0.0, 0.0
            print(f"{station.name}: switched on from the demo console", flush=True)
        if now >= next_beat:
            next_beat = now + HEARTBEAT_EVERY_S
            status = send(base_url, next_heartbeat(key, station.id, state, ALIVE, int(time.time())))
            if status != last_status:
                print(f"{station.name}: base station answered {status}", flush=True)
                last_status = status
        if pending is None and now >= next_clock:
            next_clock = now + CLOCK_EVERY_S
            clock = read_clock(base_url)
            if clock and joined_new_run(state, clock.get("run")):
                next_day = None
            if clock and (clock["running"] or clock["finished"]):
                if next_day is None:
                    next_day = first_day_to_send(state.last_day, clock["day"])
                if next_day <= clock["day"]:
                    if next_day in rows:
                        values = sensor_values(attack.current(), next_day, rows[next_day], rows)    # before signing
                        pending = next_reading(key, station.id, state, next_day, values)
                    next_day = following_day(next_day)
                    next_clock = 0.0            # behind the clock: catch up without waiting
        if pending is not None:
            status = send(base_url, pending)
            if status is not None:
                if status not in (200, 202):
                    print(f"{station.name}: reading answered {status}", flush=True)
                pending = None
        stop.wait(LOOP_EVERY_S)

    status = send(base_url, next_heartbeat(key, station.id, state, GOODBYE, int(time.time())))
    print(f"{station.name}: goodbye sent, base station answered {status}", flush=True)
    return 0


def main() -> int:
    return run(os.environ["STATION"], os.environ.get("BASE_URL", "http://base:8000"),
               os.environ.get("KEY_FILE", "/run/secrets/station_key"),
               os.environ.get("STATE_FILE", "/state/sensor.json"),
               os.environ.get("DATA_FILE", "/data/station.csv"), os.environ.get("CONTROL_DIR", "/control"))


if __name__ == "__main__":
    raise SystemExit(main())
