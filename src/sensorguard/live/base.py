"""The base station: verify every record, store it, audit the ledger, push changes to the dashboard.

    uvicorn --factory sensorguard.live.base:create_app --port 8000

Settings (environment): TRUST_FILE, DB_FILE, HISTORY_DIR, DAYS_PER_SECOND.
"""

from __future__ import annotations

import asyncio
import hmac
import json
import os
import queue
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from sensorguard.detect import trust_score
from sensorguard.trust import record as rec
from sensorguard.trust import verify as vfy
from sensorguard.trust.enrolment import Registry
from sensorguard.trust.keys import verify_signature

from .brain import LiveBrain
from .clock import SimClock
from .contract import ALIVE, BY_ID, BY_SLUG, DAY_S, GOODBYE, STATIONS, VARIABLES, decode_reading, ts_to_day
from .enrol import load_registry
from .farm import decisions as farm_decisions
from .history import load_history
from .presence import Presence
from .store import Store

STATIC = Path(__file__).with_name("static")
MAX_RECORD_BYTES = 4096
MAX_LIVE_CLIENTS = 200
CLIENT_QUEUE = 2048         # every packet is shown live, and sensors can catch up in bursts
WATCH_EVERY_S = 0.05
AUDIT_EVERY_S = 3.0
KEEPALIVE_S = 15.0

# A heartbeat proves "alive now" only if it is fresh. An older one could have been held back by an attacker.
HEARTBEAT_MAX_AGE_S = 4
HEARTBEAT_MAX_AHEAD_S = 5

HEARTBEAT_CHAIN, READING_CHAIN = "heartbeat", "reading"
UNSUPPORTED = "unsupported_type"
DUPLICATE_DAY = "duplicate_day"
OUTSIDE_RUN = "outside_run"
CHECK_NEIGHBOURS = "check_neighbours"
NEIGHBOUR_STATE = "neighbour_state"
FINAL_DAY_WAIT_S = 1.5      # the last day has no next day to show that every station had time to report
LINK_ALERT_S = 4.0          # how long a rejected packet keeps the link red
BEAT_PREFIX = "beat:"         # accepted heartbeats per station ("beat:clay")
TYPE_PREFIX = "type:"         # counters per record type ("type:reading:accept"), kept apart from the verdicts
RESET_QUIET_S = 1.0         # packets from before a reset may still be on their way
# What counts as "the defence caught something": a rejected packet, a hole, a changed ledger or a lower trust band.
CAUGHT_KINDS = ("rejected", "gap", "ledger_broken", trust_score.DEWEIGHTED, trust_score.QUARANTINED)


def _day_before(day: str) -> str:
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def _day_after(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


class BaseStation:
    """All the state of the base station. Used from one event loop, so it needs no locks."""

    def __init__(self, registry: Registry, presence: Presence | None = None, store: Store | None = None,
                 clock: SimClock | None = None, brain: LiveBrain | None = None):
        self.store = store or Store()
        self.brain = brain
        self._clients: set[asyncio.Queue] = set()
        self.assessments: dict[str, dict] = {}
        self._to_score: queue.SimpleQueue = queue.SimpleQueue()     # (station id, day, values)
        self._scored: queue.SimpleQueue = queue.SimpleQueue()       # finished results, applied on the event loop
        self._worker: threading.Thread | None = None
        self.last_score_ms: float | None = None
        if brain is not None:       # warm start: the same trust as before a restart, recomputed from stored readings
            for station in STATIONS:
                if station.slug in brain.stations:
                    result = brain.stations[station.slug].load(self.store.known_values(station.id))
                    if result is not None:
                        self.assessments[station.slug] = result
        self.presence = presence or Presence(STATIONS)
        self.clock = clock or SimClock(day=self.store.get_meta("clock_day"))
        self.watch = getattr(brain, "watch", None)      # the neighbour check: a separate alert, it never changes trust
        self.neighbour_checks: dict[str, dict] = {}
        self._checked_through = _day_before(self.clock.day)
        self._finish_due: float | None = None
        if self.watch is not None:
            rows = {s.slug: self.store.known_values(s.id) for s in STATIONS}
            bands = {s.slug: {a["day"]: a["band"] for a in self.store.assessments_of(s.id)} for s in STATIONS}
            saved = self.store.get_meta(NEIGHBOUR_STATE)
            if saved:       # a restart continues from the exact saved state
                self.watch.load(rows, bands, None)
                self.watch.restore(json.loads(saved))
                self._checked_through = self.watch.day_text[self.watch.done]
                self.neighbour_checks = self.store.latest_neighbour_checks()
            else:
                for result in self.watch.load(rows, bands, self._checked_through):
                    self.neighbour_checks[result["station"]] = result
        # Readings and heartbeats keep separate chains, restored after a restart.
        self.heartbeats = vfy.Verifier(registry, cadence=1, margin=HEARTBEAT_MAX_AGE_S - 1,
                                       future_margin=HEARTBEAT_MAX_AHEAD_S,
                                       state=self.store.load_verifier(HEARTBEAT_CHAIN))
        self.readings = vfy.Verifier(registry, cadence=DAY_S, margin=DAY_S,
                                     state=self.store.load_verifier(READING_CHAIN))
        self.registry = registry
        stored = self.store.counters()
        self.counts: Counter[str] = Counter({k: n for k, n in stored.items() if not k.startswith((TYPE_PREFIX, BEAT_PREFIX))})
        self.beats: Counter[str] = Counter({k[len(BEAT_PREFIX):]: n for k, n in stored.items() if k.startswith(BEAT_PREFIX)})
        self.by_type: Counter[str] = Counter({k[len(TYPE_PREFIX):]: n for k, n in stored.items() if k.startswith(TYPE_PREFIX)})
        self.ledger = self.store.audit(self._signature_ok)
        if not self.ledger["ok"]:
            self._record_break()
        self._published_counts: dict[str, int] = {}
        self._next_audit = 0.0
        self.run_id = int(self.store.get_meta("run_id") or 1)
        self.links: dict[str, dict] = {}            # stations whose link is under attack right now
        self.resetting = False
        self._fresh_chains: set[tuple[str, int]] = set()    # first record of a chain after a reset
        self._quiet_until = 0.0
        self._farm_cache: dict[str, tuple] = {}

    def _signature_ok(self, raw: bytes) -> bool:
        try:
            record = rec.decode(raw)
        except rec.MalformedRecord:
            return False
        certificate = self.registry.active_certificate(record.sensor_id, record.t_obs)
        return certificate is not None and certificate.key_id == record.key_id and \
            verify_signature(certificate.public_key, record.signature, record.signed_region())

    def _record_break(self) -> None:
        station = BY_SLUG[self.ledger["station"]].id if self.ledger["station"] in BY_SLUG else None
        self._incident(self.ledger["day"], "ledger_broken", station,
                       f"{self.ledger['reason']} at entry {self.ledger['first_broken']}")

    def _incident(self, day: str | None, kind: str, sensor: int | None, detail: str) -> None:
        """Keep the event and show it in the dashboard's feed."""
        self.publish({"type": "incident", **self.store.add_event(day, kind, sensor, detail)})

    # ---------------------------------------------------------------- records

    def handle(self, raw: bytes, now: int) -> vfy.Verdict:
        verdict = self._verify(raw, now)
        if verdict.decision == vfy.REJECT and time.monotonic() < self._quiet_until:
            return verdict      # a packet from before the reset, still on its way
        key = f"{verdict.decision}:{verdict.reason}"
        self.counts[key] += 1
        self.store.count(key)
        typed = f"{self._kind(verdict)}:{verdict.decision}"
        self.by_type[typed] += 1
        self.store.count(TYPE_PREFIX + typed)
        if typed.startswith("heartbeat:") and verdict.decision != vfy.REJECT and verdict.record.sensor_id in BY_ID:
            slug = BY_ID[verdict.record.sensor_id].slug
            self.beats[slug] += 1
            self.store.count(BEAT_PREFIX + slug)
        self._show_packet(raw, verdict)
        if verdict.decision == vfy.REJECT or verdict.gap:
            sensor = verdict.record.sensor_id if verdict.record and verdict.record.sensor_id in BY_ID else None
            # The record after a rejected one always shows a hole: that is the same incident, not a second one.
            same_incident = verdict.gap and sensor is not None and \
                self.links.get(BY_ID[sensor].slug, {}).get("reason") in (vfy.FORGED, vfy.REPLAY)
            if not same_incident:
                self._incident(self.clock.day, "gap" if verdict.decision != vfy.REJECT else "rejected", sensor,
                               verdict.reason)
            if sensor is not None and (verdict.gap or verdict.reason in (vfy.FORGED, vfy.REPLAY)):
                self._link_alert(BY_ID[sensor].slug, vfy.GAP if verdict.gap else verdict.reason)
        return verdict

    @staticmethod
    def _kind(verdict: vfy.Verdict) -> str:
        record = verdict.record
        return "unknown" if record is None else "heartbeat" if record.type == rec.HEARTBEAT else \
            "reading" if record.type == rec.READING else "unknown"

    def _show_packet(self, raw: bytes, verdict: vfy.Verdict) -> None:
        """One event per packet, for the live traffic view."""
        record = verdict.record
        known = record is not None and record.sensor_id in BY_ID
        kind = "unknown" if record is None else "heartbeat" if record.type == rec.HEARTBEAT else \
            "reading" if record.type == rec.READING else "unknown"
        self.publish({"type": "packet", "station": BY_ID[record.sensor_id].slug if known else None, "kind": kind,
                      "seq": record.seq if record is not None else None, "bytes": len(raw),
                      "decision": verdict.decision, "reason": verdict.reason, "gap": bool(verdict.gap)})

    def _link_alert(self, slug: str, reason: str) -> None:
        """A rejected or missing packet from a known station means someone is on the road."""
        current = self.links.get(slug)
        if reason == vfy.GAP and current and current["reason"] in (vfy.FORGED, vfy.REPLAY):
            current["until"] = time.monotonic() + LINK_ALERT_S
            return
        is_new = slug not in self.links or self.links[slug]["reason"] != reason
        self.links[slug] = {"station": slug, "reason": reason, "until": time.monotonic() + LINK_ALERT_S}
        if is_new:
            self.publish({"type": "link", "station": slug, "state": "attacked", "reason": reason})

    def _after_reset(self, chain: str, verdict: vfy.Verdict) -> vfy.Verdict:
        """After a reset, the first record of each chain starts it again: it is not a missing record."""
        key = (chain, verdict.record.sensor_id)
        if verdict.accepted and key in self._fresh_chains:
            self._fresh_chains.discard(key)
            if verdict.gap:
                return replace(verdict, gap=False, reason=vfy.OK if verdict.reason == vfy.GAP else verdict.reason)
        return verdict

    def _verify(self, raw: bytes, now: int) -> vfy.Verdict:
        try:
            record = rec.decode(raw)
        except rec.MalformedRecord:
            return vfy.Verdict(vfy.REJECT, vfy.MALFORMED)
        if record.type == rec.HEARTBEAT:
            return self._heartbeat(raw, record, now)
        if record.type == rec.READING:
            return self._reading(raw, record)
        return vfy.Verdict(vfy.REJECT, UNSUPPORTED, record=record)

    def _heartbeat(self, raw: bytes, record: rec.Record, now: int) -> vfy.Verdict:
        verdict = self._after_reset(HEARTBEAT_CHAIN, self.heartbeats.verify(raw, now))
        if verdict.accepted:
            self.store.save_verifier(HEARTBEAT_CHAIN, record.sensor_id, self.heartbeats.state[record.sensor_id])
        if verdict.decision != vfy.ACCEPT:     # rejected, or flagged as too old to prove "alive now"
            return verdict
        try:
            values, status = rec.decode_payload(record.payload)
        except rec.MalformedRecord:
            return vfy.Verdict(vfy.REJECT, vfy.MALFORMED, record=record)
        if values or status not in (ALIVE, GOODBYE):
            return vfy.Verdict(vfy.REJECT, vfy.MALFORMED, record=record)
        event = self.presence.alive(record.sensor_id) if status == ALIVE else self.presence.goodbye(record.sensor_id)
        if event:
            self.publish(self._with_trust(event))
        return verdict

    def _reading(self, raw: bytes, record: rec.Record) -> vfy.Verdict:
        # Readings are dated in simulated time, so they are judged against the shared clock.
        verdict = self._after_reset(READING_CHAIN, self.readings.verify(raw, self.clock.timestamp()))
        if not verdict.accepted:
            return verdict
        self.store.save_verifier(READING_CHAIN, record.sensor_id, self.readings.state[record.sensor_id])
        try:
            values = decode_reading(record.payload)
            if record.t_obs % DAY_S:
                raise rec.MalformedRecord("a reading is dated at midnight UTC")
        except rec.MalformedRecord:
            return vfy.Verdict(vfy.REJECT, vfy.MALFORMED, record=record)
        day = ts_to_day(record.t_obs)
        if not self.clock.start.isoformat() <= day <= self.clock.end.isoformat():
            return vfy.Verdict(vfy.REJECT, OUTSIDE_RUN, record=record)
        if self.store.has_reading(record.sensor_id, day):
            return vfy.Verdict(vfy.REJECT, DUPLICATE_DAY, record=record)
        with self.store.transaction():
            self.store.add_reading(record, raw, day, values, verdict.decision, verdict.reason)
        self.publish({"type": "reading", "station": BY_ID[record.sensor_id].slug, "day": day,
                      "decision": verdict.decision, "reason": verdict.reason, "signature_ok": True,
                      "values": dict(zip(VARIABLES, values))})
        if self.brain is not None:
            self._to_score.put((record.sensor_id, day, values))
        return verdict

    # ---------------------------------------------------------------- the live brain

    def start_scoring(self) -> None:
        """Score in one background thread, so a slow day can never delay a heartbeat."""
        if self.brain is not None and self._worker is None:
            self._worker = threading.Thread(target=self._score_loop, name="scorer", daemon=True)
            self._worker.start()

    def stop_scoring(self) -> None:
        if self._worker is not None:
            self._to_score.put(None)
            self._worker.join(timeout=3)
            self._worker = None

    def _score_loop(self) -> None:
        while (item := self._to_score.get()) is not None:
            self._score_one(item)

    def _score_one(self, item: tuple) -> None:
        if item[0] == CHECK_NEIGHBOURS:
            try:
                checks = self.watch.evaluate(item[1])
                self._scored.put((CHECK_NEIGHBOURS, (checks, self.watch.snapshot())))
            except Exception as error:
                print(f"neighbour check failed on {item[1]}: {error!r}", flush=True)
            return
        sensor, day, values = item
        slug = BY_ID[sensor].slug
        try:
            result = self.brain.stations[slug].step(day, values)
            if self.watch is not None:
                self.watch.add_reading(slug, day, values)
                self.watch.note_band(slug, day, result["band"])
            self._scored.put((sensor, result))
        except Exception as error:      # one bad day must not stop the scoring of the others
            print(f"scoring failed for {slug} on {day}: {error!r}", flush=True)

    def _queue_neighbour_checks(self) -> None:
        """A day is checked once the clock has moved on, so every station had time to report it."""
        if self.watch is None:
            return
        through = _day_before(self.clock.day)
        if self.clock.finished:
            now = time.monotonic()
            if self._finish_due is None:
                self._finish_due = now + FINAL_DAY_WAIT_S
            if now >= self._finish_due:
                through = self.clock.day
        while self._checked_through < through:
            self._checked_through = _day_after(self._checked_through)
            self._to_score.put((CHECK_NEIGHBOURS, self._checked_through))

    def score_now(self) -> None:
        """Score everything waiting, without the thread (used by the tests)."""
        while not self._to_score.empty():
            item = self._to_score.get()
            if item is not None:
                self._score_one(item)
        self._apply_scores()

    def _apply_scores(self) -> None:
        while True:
            try:
                sensor, result = self._scored.get_nowait()
            except queue.Empty:
                return
            if sensor == CHECK_NEIGHBOURS:
                checks, snapshot = result
                with self.store.transaction():
                    for check in checks:
                        self.store.add_neighbour_check(BY_SLUG[check["station"]].id, check)
                    self.store.set_meta(NEIGHBOUR_STATE, json.dumps(snapshot))
                for check in checks:
                    previous = self.neighbour_checks.get(check["station"], {})
                    station_id = BY_SLUG[check["station"]].id
                    if check["status"] == "disagree" and previous.get("status") != "disagree":
                        self._incident(check["day"], "neighbours", station_id, check["variable"] or "")
                    if check["rain_alarm"] and not previous.get("rain_alarm"):
                        self._incident(check["day"], "rain", station_id, "rain gauge")
                    self.neighbour_checks[check["station"]] = check
                    self.publish({"type": "neighbours", **check})
                continue
            slug = BY_ID[sensor].slug
            before = self.assessments.get(slug, {}).get("band")
            self.assessments[slug] = result
            self.last_score_ms = result.get("seconds", 0.0) * 1000
            self.store.add_assessment(sensor, result)
            if result["band"] != before and result["band"] != trust_score.TRUSTED:
                self._incident(result["day"], result["band"], sensor, result["evidence"])
            elif result["band"] != before and before is not None:
                self._incident(result["day"], "recovered", sensor, result["evidence"])
            self.publish({"type": "trust", **self._public(result)})

    @staticmethod
    def _public(result: dict) -> dict:
        keys = ("station", "day", "probability", "trust", "band", "evidence", "alarms", "meters")
        return {key: result[key] for key in keys if key in result}

    def _with_trust(self, event: dict) -> dict:
        result = self.assessments.get(event["station"])
        return {**event, "trust": result["trust"], "band": result["band"]} if result else event

    # ---------------------------------------------------------------- demo reset

    async def reset(self) -> dict:
        """Back to the first day, in a few seconds, without restarting any container."""
        started = time.perf_counter()
        self.resetting = True
        try:
            await asyncio.to_thread(self.stop_scoring)
            for pending in (self._to_score, self._scored):
                while not pending.empty():
                    pending.get()
            self.store.clear_run()
            self.run_id += 1
            self.store.set_meta("run_id", str(self.run_id))
            self.clock.reset()
            self.counts.clear()
            self.by_type.clear()
            self.beats.clear()
            self._published_counts = {}
            self.links.clear()
            self._farm_cache.clear()
            self.assessments, self.neighbour_checks = {}, {}
            self.last_score_ms = None
            self.heartbeats.state.clear()
            self.readings.state.clear()
            self._fresh_chains = {(chain, s.id) for chain in (HEARTBEAT_CHAIN, READING_CHAIN) for s in STATIONS}
            self._checked_through = _day_before(self.clock.day)
            self._finish_due = None
            if self.brain is not None:
                rows = {s.slug: self.store.known_values(s.id) for s in STATIONS}
                self.assessments, self.neighbour_checks = await asyncio.to_thread(self._rebuild_brain, rows)
            self.ledger = self.store.audit()
            self.presence.refresh_online()
            self._quiet_until = time.monotonic() + RESET_QUIET_S
        finally:
            self.resetting = False
        self.start_scoring()
        self.publish(self.state())
        return {"run": self.run_id, "day": self.clock.day, "seconds": round(time.perf_counter() - started, 2)}

    def _rebuild_brain(self, rows: dict[str, dict]) -> tuple[dict, dict]:
        self.brain.fresh()
        assessments = {}
        for slug, known in rows.items():
            if slug in self.brain.stations:
                result = self.brain.stations[slug].load(known)
                if result is not None:
                    assessments[slug] = result
        self.watch = getattr(self.brain, "watch", None)
        checks = {}
        if self.watch is not None:
            checks = {r["station"]: r for r in self.watch.load(rows, {}, self._checked_through)}
        return assessments, checks

    # ---------------------------------------------------------------- live updates

    def state(self) -> dict:
        latest = {BY_ID[sensor].slug: reading for sensor, reading in self.store.latest_readings().items()}
        return {"type": "state", "server_time": time.time(),
                "stations": [self._with_trust(event) for event in self.presence.snapshot()],
                "records": self.record_counts(), "clock": self.clock.as_dict(), "ledger": self.ledger,
                "latest": latest, "history_days": self.store.history_days(),
                "assessments": {slug: self._public(result) for slug, result in self.assessments.items()},
                "neighbours": self.neighbour_checks, "run": self.run_id, "events": self.store.recent_events(),
                "heartbeats": {s.slug: self.beats.get(s.slug, 0) for s in STATIONS},
                "links": {slug: {"state": "attacked", "reason": link["reason"]} for slug, link in self.links.items()},
                "scoring": {"enabled": self.brain is not None, "waiting": self._to_score.qsize(),
                            "last_ms": self.last_score_ms}}

    def curves(self, slug: str, after: str = "") -> dict:
        """One station, day by day: what it reported, what its two witnesses expected, and its trust."""
        sensor = BY_SLUG[slug].id
        out = {"station": slug, "run": self.run_id, "days": [], "bands": None}
        if self.resetting:
            return out
        brain = self.brain.stations.get(slug) if self.brain is not None else None
        if brain is not None:
            out["bands"] = {"suspicious": float(brain.bands.deweight), "quarantine": float(brain.bands.quarantine)}
        trust = {row["day"]: row for row in self.store.assessments_of(sensor) if row["day"] > after}
        for reading in self.store.readings_of(sensor):
            day = reading["day"]
            if day <= after:
                continue
            scored = trust.get(day, {})
            out["days"].append({"day": day, "reported": reading["values"],
                                "nasa": brain.expected(day) if brain is not None else {},
                                "neighbours": self.watch.expected(slug, day) if self.watch is not None else {},
                                "trust": scored.get("trust"), "band": scored.get("band"),
                                "alarm": bool(scored.get("alarm", False))})
        return out

    def farm(self, slug: str, after: str = "") -> dict:
        """The farm decision with and without SensorGuard, up to the last day that is fully scored."""
        out = {"station": slug, "run": self.run_id, "days": []}
        brain = self.brain.stations.get(slug) if self.brain is not None and not self.resetting else None
        through = self.assessments.get(slug, {}).get("day")
        if brain is None or through is None:
            return out
        key = (self.run_id, through)
        cached = self._farm_cache.get(slug)
        if cached is None or cached[0] != key:
            cached = (key, farm_decisions(brain, self.clock.start.isoformat(), through))
            self._farm_cache[slug] = cached
        out["days"] = [row for row in cached[1] if row["day"] > after]
        return out

    def record_counts(self) -> dict:
        accepted = sum(n for key, n in self.counts.items() if not key.startswith(vfy.REJECT))
        rejected = sum(n for key, n in self.counts.items() if key.startswith(vfy.REJECT))
        def of(kind: str) -> dict:
            mine = {k: n for k, n in self.by_type.items() if k.startswith(f"{kind}:")}
            return {"accepted": sum(n for k, n in mine.items() if not k.endswith(f":{vfy.REJECT}")),
                    "rejected": sum(n for k, n in mine.items() if k.endswith(f":{vfy.REJECT}"))}
        return {"accepted": accepted, "rejected": rejected, "readings": of("reading"), "heartbeats": of("heartbeat"),
                "by_verdict": dict(sorted(self.counts.items()))}

    def audit(self) -> dict:
        """Re-check the ledger. A break is recorded, pushed to the screens, and stays until the demo is reset."""
        self.store.trim_events()
        if not self.ledger["ok"]:
            return self.ledger
        before = self.ledger
        self.ledger = self.store.audit()
        if not self.ledger["ok"]:
            self._record_break()
        if (before["ok"], before["entries"]) != (self.ledger["ok"], self.ledger["entries"]):
            self.publish({"type": "ledger", **self.ledger})
        return self.ledger

    def tick(self) -> None:
        """Called many times per second: expire silent stations, move the clock, publish changes."""
        if self.resetting:
            return
        self._apply_scores()
        now = time.monotonic()
        for slug in [s for s, link in self.links.items() if now >= link["until"]]:
            del self.links[slug]
            self.publish({"type": "link", "station": slug, "state": "ok", "reason": None})
        for event in self.presence.expire():
            self.publish(self._with_trust(event))
        if self.clock.update(any(s["online"] for s in self.presence.snapshot())):
            self.store.set_meta("clock_day", self.clock.day)
            self.publish({"type": "clock", **self.clock.as_dict()})
        self._queue_neighbour_checks()
        counts = dict(self.counts)
        if counts != self._published_counts:
            self._published_counts = counts
            self.publish({"type": "record", **self.record_counts()})
        now = time.monotonic()
        if now >= self._next_audit:
            self._next_audit = now + AUDIT_EVERY_S
            self.audit()

    def subscribe(self) -> asyncio.Queue | None:
        if len(self._clients) >= MAX_LIVE_CLIENTS:
            return None
        queue: asyncio.Queue = asyncio.Queue(CLIENT_QUEUE)
        self._clients.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._clients.discard(queue)

    def publish(self, event: dict) -> None:
        for queue in self._clients:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:       # a slow client: end its stream, it reconnects with a full state
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait(None)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, separators=(',', ':'))}\n\n"


def _build(trust_file: str | Path | None, db_file: str | Path | None, history_dir: str | Path | None) -> BaseStation:
    store = Store(db_file or os.environ.get("DB_FILE", "/data/base.sqlite"))
    folder = history_dir or os.environ.get("HISTORY_DIR")
    if folder:
        load_history(store, folder)
    clock = SimClock(days_per_second=float(os.environ.get("DAYS_PER_SECOND", "1")), day=store.get_meta("clock_day"))
    models = os.environ.get("MODELS_DIR")
    brain = LiveBrain(models) if models else None
    return BaseStation(load_registry(trust_file or os.environ.get("TRUST_FILE", "/keys/trust.json")),
                       store=store, clock=clock, brain=brain)


def create_app(trust_file: str | Path | None = None, base: BaseStation | None = None,
               db_file: str | Path | None = None, history_dir: str | Path | None = None,
               control_token: str | None = None) -> FastAPI:
    if base is None:
        base = _build(trust_file, db_file, history_dir)
    token = control_token
    token_file = os.environ.get("CONTROL_TOKEN_FILE")
    if token is None and token_file and Path(token_file).exists():
        token = Path(token_file).read_text(encoding="utf-8").strip()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async def watch() -> None:
            while True:
                base.tick()
                await asyncio.sleep(WATCH_EVERY_S)

        base.start_scoring()
        task = asyncio.create_task(watch())
        yield
        task.cancel()
        base.stop_scoring()

    app = FastAPI(title="SensorGuard base station", docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan)
    app.state.base = base

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.post("/ingest")
    async def ingest(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_RECORD_BYTES:
                return JSONResponse({"decision": vfy.REJECT, "reason": "too_large"}, status_code=413)
        if base.resetting:
            return JSONResponse({"decision": vfy.REJECT, "reason": "resetting"}, status_code=503)
        verdict = base.handle(bytes(body), int(time.time()))
        code = 200 if verdict.decision == vfy.ACCEPT else 202 if verdict.decision == vfy.FLAG else \
            400 if verdict.reason == vfy.MALFORMED else 403
        return JSONResponse({"decision": verdict.decision, "reason": verdict.reason}, status_code=code)

    @app.get("/clock")
    async def clock():
        return {**base.clock.as_dict(), "run": base.run_id}

    def allowed(request: Request) -> bool:
        given = request.headers.get("x-control-token", "")
        return bool(token) and hmac.compare_digest(given.encode(), token.encode())

    @app.post("/control/pause")
    async def control_pause(request: Request):
        """The presenter stops the simulated days to explain an attack.  Heartbeats go on, so stations stay online."""
        if not allowed(request):
            return JSONResponse({"error": "not found"}, status_code=404)
        try:
            body = await request.json()
        except ValueError:
            body = {}
        base.clock.paused = bool(body.get("paused", True)) if isinstance(body, dict) else True
        return {"paused": base.clock.paused, "day": base.clock.day}

    @app.post("/control/reset")
    async def control_reset(request: Request):
        if not allowed(request):
            return JSONResponse({"error": "not found"}, status_code=404)
        if base.resetting:
            return JSONResponse({"error": "already resetting"}, status_code=409)
        return await base.reset()

    @app.get("/api/state")
    async def api_state():
        return base.state()

    @app.get("/api/readings/{slug}")
    async def api_readings(slug: str):
        if slug not in BY_SLUG:
            return JSONResponse({"error": "unknown station"}, status_code=404)
        return {"station": slug, "readings": base.store.readings_of(BY_SLUG[slug].id)}

    @app.get("/api/trust/{slug}")
    async def api_trust(slug: str):
        if slug not in BY_SLUG:
            return JSONResponse({"error": "unknown station"}, status_code=404)
        return {"station": slug, "days": base.store.assessments_of(BY_SLUG[slug].id)}

    @app.get("/api/neighbours/{slug}")
    async def api_neighbours(slug: str):
        if slug not in BY_SLUG:
            return JSONResponse({"error": "unknown station"}, status_code=404)
        return {"station": slug, "days": base.store.neighbour_checks_of(BY_SLUG[slug].id)}

    @app.get("/api/curves/{slug}")
    async def api_curves(slug: str, after: str = ""):
        if slug not in BY_SLUG:
            return JSONResponse({"error": "unknown station"}, status_code=404)
        return base.curves(slug, after)

    @app.get("/api/farm/{slug}")
    async def api_farm(slug: str, after: str = ""):
        if slug not in BY_SLUG:
            return JSONResponse({"error": "unknown station"}, status_code=404)
        return await asyncio.to_thread(base.farm, slug, after)

    @app.get("/api/first-catch/{slug}")
    async def api_first_catch(slug: str, since: float = 0.0):
        """The first time the defence flagged this station after a moment.  It is asked a time, never told an attack."""
        if slug not in BY_SLUG:
            return JSONResponse({"error": "unknown station"}, status_code=404)
        return {"station": slug, "event": base.store.first_event(BY_SLUG[slug].id, CAUGHT_KINDS, since)}

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    @app.get("/events")
    async def events():
        queue = base.subscribe()
        if queue is None:
            return JSONResponse({"error": "too many live clients"}, status_code=503)

        async def stream():
            try:
                yield _sse(base.state())
                while True:
                    try:
                        event = await asyncio.wait_for(queue.get(), KEEPALIVE_S)
                    except TimeoutError:
                        yield ": keepalive\n\n"
                        continue
                    if event is None:
                        return
                    yield _sse(event)
            finally:
                base.unsubscribe(queue)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/")
    async def dashboard():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
