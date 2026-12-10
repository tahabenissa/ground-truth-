"""Durable state of the base station, in one SQLite file.

The ledger holds every accepted signed reading, chained by hash (same link as trust/ledger.py). ``audit`` proves that
the stored readings still match it, so a value rewritten in the database after verification is found.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

from sensorguard.trust import record as rec
from sensorguard.trust.ledger import GENESIS, _link
from sensorguard.trust.verify import StationState

from .contract import BY_ID, VARIABLES, decode_reading, ts_to_day

KEEP_EVENTS = 5000

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS counters (key TEXT PRIMARY KEY, n INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS verifier_state (
    chain TEXT NOT NULL, sensor_id INTEGER NOT NULL, last_seq INTEGER NOT NULL,
    last_hash BLOB NOT NULL, last_arrival INTEGER NOT NULL, PRIMARY KEY (chain, sensor_id));
CREATE TABLE IF NOT EXISTS ledger (
    idx INTEGER PRIMARY KEY, payload BLOB NOT NULL, prev_hash BLOB NOT NULL, entry_hash BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS readings (
    station_id INTEGER NOT NULL, day TEXT NOT NULL, seq INTEGER NOT NULL,
    temp_c REAL, rh_pct REAL, wind_ms REAL, precip_mm REAL, solar_mj_m2 REAL,
    decision TEXT NOT NULL, reason TEXT NOT NULL, ledger_index INTEGER NOT NULL UNIQUE,
    PRIMARY KEY (station_id, day));
CREATE TABLE IF NOT EXISTS history (
    station_id INTEGER NOT NULL, day TEXT NOT NULL,
    temp_c REAL, rh_pct REAL, wind_ms REAL, precip_mm REAL, solar_mj_m2 REAL,
    PRIMARY KEY (station_id, day));
CREATE TABLE IF NOT EXISTS assessments (
    station_id INTEGER NOT NULL, day TEXT NOT NULL, probability REAL NOT NULL, trust REAL NOT NULL,
    band TEXT NOT NULL, evidence TEXT NOT NULL, alarm INTEGER NOT NULL, score_ms REAL NOT NULL,
    PRIMARY KEY (station_id, day));
CREATE TABLE IF NOT EXISTS neighbour_checks (
    station_id INTEGER NOT NULL, day TEXT NOT NULL, status TEXT NOT NULL, trust REAL NOT NULL, voters INTEGER NOT NULL,
    rain_alarm INTEGER NOT NULL, variable TEXT, PRIMARY KEY (station_id, day));
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, day TEXT, kind TEXT NOT NULL,
    station_id INTEGER, detail TEXT NOT NULL);
"""


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        # One connection, used from the server's single event loop.
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)
        # Kept in memory only: someone who rewrites the whole chain in the file cannot change this.
        head = self.db.execute("SELECT idx, entry_hash FROM ledger ORDER BY idx DESC LIMIT 1").fetchone()
        self.anchor_entries = head["idx"] + 1 if head else 0
        self.anchor_head = bytes(head["entry_hash"]) if head else GENESIS

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    # ---------------------------------------------------------------- small state

    def get_meta(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute("INSERT INTO meta VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                        (key, value))

    def counters(self) -> dict[str, int]:
        return {row["key"]: row["n"] for row in self.db.execute("SELECT key, n FROM counters")}

    def count(self, key: str) -> None:
        self.db.execute("INSERT INTO counters VALUES (?, 1) ON CONFLICT (key) DO UPDATE SET n = n + 1", (key,))

    def load_verifier(self, chain: str) -> dict[int, StationState]:
        rows = self.db.execute("SELECT * FROM verifier_state WHERE chain = ?", (chain,))
        return {r["sensor_id"]: StationState(r["last_seq"], bytes(r["last_hash"]), r["last_arrival"]) for r in rows}

    def save_verifier(self, chain: str, sensor_id: int, state: StationState) -> None:
        self.db.execute(
            "INSERT INTO verifier_state VALUES (?, ?, ?, ?, ?) ON CONFLICT (chain, sensor_id) DO UPDATE SET "
            "last_seq = excluded.last_seq, last_hash = excluded.last_hash, last_arrival = excluded.last_arrival",
            (chain, sensor_id, state.last_seq, state.last_hash, state.last_arrival))

    def add_event(self, day: str | None, kind: str, station_id: int | None, detail: str) -> dict:
        at = time.time()
        cursor = self.db.execute("INSERT INTO events (at, day, kind, station_id, detail) VALUES (?, ?, ?, ?, ?)",
                                 (at, day, kind, station_id, detail))
        return {"id": cursor.lastrowid, "at": at, "day": day, "kind": kind,
                "station": BY_ID[station_id].slug if station_id in BY_ID else None, "detail": detail}

    def recent_events(self, limit: int = 40) -> list[dict]:
        """The newest events, oldest first."""
        rows = self.db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r["id"], "at": r["at"], "day": r["day"], "kind": r["kind"],
                 "station": BY_ID[r["station_id"]].slug if r["station_id"] in BY_ID else None,
                 "detail": r["detail"]} for r in reversed(rows)]

    def first_event(self, station_id: int, kinds: tuple[str, ...], since: float) -> dict | None:
        """The oldest event of these kinds for one station, recorded at or after a wall-clock time."""
        marks = ", ".join("?" * len(kinds))
        row = self.db.execute(f"SELECT * FROM events WHERE station_id = ? AND at >= ? AND kind IN ({marks}) "
                              "ORDER BY id LIMIT 1", (station_id, since, *kinds)).fetchone()
        if row is None:
            return None
        return {"id": row["id"], "at": row["at"], "day": row["day"], "kind": row["kind"],
                "station": BY_ID[station_id].slug, "detail": row["detail"]}

    def trim_events(self) -> None:
        self.db.execute("DELETE FROM events WHERE id <= (SELECT MAX(id) FROM events) - ?", (KEEP_EVENTS,))

    def clear_run(self) -> None:
        """Back to the first day of the demo.  The clean history stays."""
        with self.transaction():
            for table in ("readings", "ledger", "verifier_state", "counters", "events", "assessments", "neighbour_checks"):
                self.db.execute(f"DELETE FROM {table}")
            self.db.execute("DELETE FROM meta WHERE key != 'run_id'")
        self.anchor_entries, self.anchor_head = 0, GENESIS

    # ---------------------------------------------------------------- readings and ledger

    def has_reading(self, station_id: int, day: str) -> bool:
        return self.db.execute("SELECT 1 FROM readings WHERE station_id = ? AND day = ?",
                               (station_id, day)).fetchone() is not None

    def add_reading(self, record: rec.Record, raw: bytes, day: str, values: list[float | None],
                    decision: str, reason: str) -> int:
        """Store one reading and its ledger entry. Call it inside a transaction."""
        index = self.anchor_entries
        entry_hash = _link(self.anchor_head, index, raw)
        self.db.execute("INSERT INTO ledger VALUES (?, ?, ?, ?)", (index, raw, self.anchor_head, entry_hash))
        self.db.execute("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (record.sensor_id, day, record.seq, *values, decision, reason, index))
        self.anchor_entries, self.anchor_head = index + 1, entry_hash
        return index

    def latest_readings(self) -> dict[int, dict]:
        rows = self.db.execute("SELECT r.* FROM readings r JOIN (SELECT station_id, MAX(day) AS day FROM readings "
                               "GROUP BY station_id) m ON r.station_id = m.station_id AND r.day = m.day")
        return {r["station_id"]: _reading(r) for r in rows}

    def readings_of(self, station_id: int) -> list[dict]:
        rows = self.db.execute("SELECT * FROM readings WHERE station_id = ? ORDER BY day", (station_id,))
        return [_reading(r) for r in rows]

    def audit(self, signature_ok: Callable[[bytes], bool] | None = None) -> dict:
        """Recompute the chain and compare every stored reading with the signed record in the ledger.

        ``signature_ok`` also re-checks every station signature. It is used at start-up, when the head kept in
        memory is gone, so a chain rebuilt in the file while the server was down is still found.
        """
        started = time.perf_counter()
        rows = self.db.execute(
            "SELECT l.idx, l.payload, l.prev_hash, l.entry_hash, r.station_id, r.day, r.seq, r.temp_c, r.rh_pct, "
            "r.wind_ms, r.precip_mm, r.solar_mj_m2 FROM ledger l LEFT JOIN readings r ON r.ledger_index = l.idx "
            "ORDER BY l.idx").fetchall()
        extra = self.db.execute("SELECT COUNT(*) AS n FROM readings").fetchone()["n"] - \
            sum(1 for row in rows if row["station_id"] is not None)

        def result(index: int | None, reason: str | None, row=None) -> dict:
            station, day = None, None
            if row is not None:
                try:
                    signed = rec.decode(bytes(row["payload"]))
                    station, day = BY_ID[signed.sensor_id].slug, ts_to_day(signed.t_obs)
                except (rec.MalformedRecord, KeyError, ValueError, OverflowError, OSError):
                    pass
            return {"ok": index is None and reason is None, "entries": len(rows), "first_broken": index,
                    "station": station, "day": day, "reason": reason,
                    "checked_ms": round((time.perf_counter() - started) * 1000, 2)}

        previous = GENESIS
        for position, row in enumerate(rows):
            payload = bytes(row["payload"])
            if row["idx"] != position or bytes(row["prev_hash"]) != previous:
                return result(position, "chain_broken", row)
            if _link(previous, position, payload) != bytes(row["entry_hash"]):
                return result(position, "entry_changed", row)
            previous = bytes(row["entry_hash"])
            if row["station_id"] is None:
                return result(position, "reading_removed", row)
            if not _matches(row, payload):
                return result(position, "reading_changed", row)
            if signature_ok is not None and not signature_ok(payload):
                return result(position, "signature_invalid", row)
        if len(rows) < self.anchor_entries:
            return result(len(rows), "entries_removed")
        if self.anchor_entries and bytes(rows[self.anchor_entries - 1]["entry_hash"]) != self.anchor_head:
            return result(self.anchor_entries - 1, "chain_replaced", rows[self.anchor_entries - 1])
        if extra:
            return result(len(rows), "reading_outside_ledger")
        return result(None, None)

    # ---------------------------------------------------------------- warm start

    def history_days(self) -> int:
        return self.db.execute("SELECT COUNT(*) AS n FROM history").fetchone()["n"]

    def add_history(self, rows: Iterable[tuple]) -> None:
        with self.transaction():
            self.db.executemany("INSERT OR IGNORE INTO history VALUES (?, ?, ?, ?, ?, ?, ?)", rows)

    def known_values(self, station_id: int) -> dict[str, list[float | None]]:
        """Every value the base station holds for a station: its clean past, then the readings it accepted."""
        columns = ", ".join(VARIABLES)
        out: dict[str, list[float | None]] = {}
        for table in ("history", "readings"):
            for row in self.db.execute(f"SELECT day, {columns} FROM {table} WHERE station_id = ? ORDER BY day",
                                       (station_id,)):
                out[row["day"]] = [row[name] for name in VARIABLES]
        return out

    # ---------------------------------------------------------------- trust

    def add_assessment(self, station_id: int, result: dict) -> None:
        self.db.execute("INSERT OR REPLACE INTO assessments VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (station_id, result["day"], result["probability"], result["trust"], result["band"],
                         result["evidence"], int(result["alarm"]), result.get("seconds", 0.0) * 1000))

    def add_neighbour_check(self, station_id: int, result: dict) -> None:
        self.db.execute("INSERT OR REPLACE INTO neighbour_checks VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (station_id, result["day"], result["status"], result["trust"], result["voters"],
                         int(result["rain_alarm"]), result["variable"]))

    def neighbour_checks_of(self, station_id: int) -> list[dict]:
        rows = self.db.execute("SELECT * FROM neighbour_checks WHERE station_id = ? ORDER BY day", (station_id,))
        return [{"day": r["day"], "status": r["status"], "trust": r["trust"], "voters": r["voters"],
                 "rain_alarm": bool(r["rain_alarm"]), "variable": r["variable"]} for r in rows]

    def latest_neighbour_checks(self) -> dict[str, dict]:
        rows = self.db.execute("SELECT c.* FROM neighbour_checks c JOIN (SELECT station_id, MAX(day) AS day FROM "
                               "neighbour_checks GROUP BY station_id) m ON c.station_id = m.station_id AND c.day = m.day")
        return {BY_ID[r["station_id"]].slug: {"station": BY_ID[r["station_id"]].slug, "day": r["day"], "status": r["status"],
                                              "trust": r["trust"], "voters": r["voters"],
                                              "rain_alarm": bool(r["rain_alarm"]), "variable": r["variable"]} for r in rows}

    def assessments_of(self, station_id: int) -> list[dict]:
        rows = self.db.execute("SELECT * FROM assessments WHERE station_id = ? ORDER BY day", (station_id,))
        return [{"day": r["day"], "probability": r["probability"], "trust": r["trust"], "band": r["band"],
                 "evidence": r["evidence"], "alarm": bool(r["alarm"]), "score_ms": r["score_ms"]} for r in rows]


def _reading(row: sqlite3.Row) -> dict:
    return {"station": BY_ID[row["station_id"]].slug, "day": row["day"], "decision": row["decision"],
            "reason": row["reason"], "values": {name: row[name] for name in VARIABLES}}


def _matches(row: sqlite3.Row, payload: bytes) -> bool:
    try:
        signed = rec.decode(payload)
        values = decode_reading(signed.payload)
        same_identity = (signed.sensor_id, signed.seq, ts_to_day(signed.t_obs)) == (row["station_id"], row["seq"], row["day"])
    except (rec.MalformedRecord, ValueError, OverflowError, OSError):
        return False
    return same_identity and values == [row[name] for name in VARIABLES]
