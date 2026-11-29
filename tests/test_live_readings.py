"""Stage 2 of the live network: shared clock, signed readings, durable state, ledger audit, warm start."""

from __future__ import annotations

import hashlib
import json

import pytest

from sensorguard.live.base import BaseStation
from sensorguard.live.clock import SimClock
from sensorguard.live.contract import (
    ALIVE, BY_SLUG, DEMO_START, STATIONS, VARIABLES, day_to_ts, decode_reading, encode_reading,
)
from sensorguard.live.enrol import enrol, load_registry
from sensorguard.live.history import load_history
from sensorguard.live.sensor import (
    SensorState, first_day_to_send, load_station_file, next_heartbeat, next_reading,
)
from sensorguard.live.store import Store
from sensorguard.trust import record as rec
from sensorguard.trust.keys import FileSecureElement, sign_record
from sensorguard.trust.ledger import GENESIS, _link

CLAY = BY_SLUG["clay"]
VALUES = [24.125, 61.5, 2.25, 0.0, 21.75]
NEXT_DAY = "2024-06-16"


class FakeTime:
    def __init__(self):
        self.t = 50.0

    def __call__(self):
        return self.t


@pytest.fixture
def keys(tmp_path):
    enrol(tmp_path / "keys")
    return tmp_path / "keys"


@pytest.fixture
def key(keys):
    return FileSecureElement.load(keys / "sensors" / "clay" / "station.key")


@pytest.fixture
def registry(keys):
    return load_registry(keys / "base" / "trust.json")


@pytest.fixture
def base(registry):
    return BaseStation(registry)


def stored(base, slug="clay"):
    return base.store.readings_of(BY_SLUG[slug].id)


def test_a_reading_is_139_bytes_and_keeps_its_values(key, tmp_path):
    raw = next_reading(key, CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, VALUES)
    assert len(raw) == 139
    record = rec.decode(raw)
    assert record.type == rec.READING and record.t_obs == day_to_ts(DEMO_START)
    assert decode_reading(record.payload) == VALUES


def test_missing_values_stay_missing():
    values = [20.0, None, 3.0, None, 18.0]
    assert decode_reading(encode_reading(values)) == values


@pytest.mark.parametrize("payload", [
    rec.encode_payload([1.0, 2.0, 3.0, 4.0], 0),            # too few values
    rec.encode_payload([1.0, 2.0, 3.0, 4.0, 5.0], 32),      # unknown status bit
    rec.encode_payload([1.0, 2.0, 3.0, 4.0, 5.0], 1),       # "missing", yet it carries a value
])
def test_malformed_reading_payloads_are_refused(payload):
    with pytest.raises(rec.MalformedRecord):
        decode_reading(payload)


def test_clock_waits_for_a_station_then_advances_and_stops_at_the_end():
    now = FakeTime()
    clock = SimClock("2024-06-15", "2024-06-17", 2.0, monotonic=now)
    now.t += 10
    assert not clock.update(False) and clock.day == "2024-06-15"
    assert clock.update(True) and clock.running
    now.t += 0.4
    assert not clock.update(True) and clock.day == "2024-06-15"
    now.t += 0.1
    assert clock.update(True) and clock.day == "2024-06-16"
    now.t += 60
    clock.update(True)
    assert clock.day == "2024-06-17" and clock.finished and not clock.running


def test_clock_does_not_jump_after_a_pause():
    now = FakeTime()
    clock = SimClock("2024-06-15", "2024-12-31", 1.0, monotonic=now)
    clock.update(True)
    clock.update(False)
    now.t += 100
    clock.update(True)
    assert clock.day == "2024-06-15"


def test_reading_is_stored_and_ledgered(base, key, tmp_path):
    raw = next_reading(key, CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, VALUES)
    assert base.handle(raw, 0).decision == "accept"
    assert [r["values"] for r in stored(base)] == [dict(zip(VARIABLES, VALUES))]
    assert base.audit()["ok"] and base.ledger["entries"] == 1


def test_missing_day_is_stored_as_missing(base, key, tmp_path):
    raw = next_reading(key, CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, [None] * 5)
    base.handle(raw, 0)
    assert set(stored(base)[0]["values"].values()) == {None}
    assert base.audit()["ok"]


def test_reading_for_a_future_day_is_rejected(base, key, tmp_path):
    raw = next_reading(key, CLAY.id, SensorState(tmp_path / "s.json"), NEXT_DAY, VALUES)
    assert base.handle(raw, 0).reason == "stale"
    assert stored(base) == []


def test_reading_before_the_run_is_rejected(base, key, tmp_path):
    raw = next_reading(key, CLAY.id, SensorState(tmp_path / "s.json"), "2024-06-14", VALUES)
    assert base.handle(raw, 0).reason == "outside_run"
    assert stored(base) == []


def test_second_reading_for_the_same_day_is_rejected(base, key, tmp_path):
    state = SensorState(tmp_path / "s.json")
    base.handle(next_reading(key, CLAY.id, state, DEMO_START, VALUES), 0)
    verdict = base.handle(next_reading(key, CLAY.id, state, DEMO_START, [v + 1 for v in VALUES]), 0)
    assert verdict.reason == "duplicate_day"
    assert stored(base)[0]["values"]["temp_c"] == VALUES[0]


def test_changed_and_replayed_readings_are_rejected(base, key, tmp_path):
    raw = next_reading(key, CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, VALUES)
    changed = bytearray(raw)
    changed[rec.HEADER_SIZE + 2] ^= 1
    assert base.handle(bytes(changed), 0).reason == "forged"
    assert base.handle(raw, 0).decision == "accept"
    assert base.handle(raw, 0).reason == "replay"
    assert len(stored(base)) == 1


def test_readings_and_heartbeats_keep_separate_chains(base, key, tmp_path, monkeypatch):
    state = SensorState(tmp_path / "s.json")
    now = day_to_ts("2026-11-23")
    assert base.handle(next_heartbeat(key, CLAY.id, state, ALIVE, now), now).reason == "ok"
    assert base.handle(next_reading(key, CLAY.id, state, DEMO_START, VALUES), now).reason == "ok"
    assert base.handle(next_heartbeat(key, CLAY.id, state, ALIVE, now), now).reason == "ok"


def test_restart_keeps_clock_chain_and_replay_protection(registry, key, tmp_path):
    path = tmp_path / "base.sqlite"
    state = SensorState(tmp_path / "s.json")
    first = BaseStation(registry, store=Store(path), clock=SimClock(day=DEMO_START))
    old = next_reading(key, CLAY.id, state, DEMO_START, VALUES)
    first.handle(old, 0)
    first.store.set_meta("clock_day", NEXT_DAY)
    first.store.db.close()

    second = BaseStation(registry, store=Store(path))
    assert second.clock.day == NEXT_DAY
    assert second.handle(old, 0).reason == "replay"
    verdict = second.handle(next_reading(key, CLAY.id, state, NEXT_DAY, VALUES), 0)
    assert (verdict.decision, verdict.reason) == ("accept", "ok")
    assert len(stored(second)) == 2 and second.audit()["ok"]


def filled(base, key, tmp_path, days=("2024-06-15", "2024-06-16")):
    state = SensorState(tmp_path / "s.json")
    for day in days:
        base.clock.current = base.clock.current.fromisoformat(day)
        assert base.handle(next_reading(key, CLAY.id, state, day, VALUES), 0).decision == "accept"
    assert base.audit()["ok"]
    return base


def test_audit_finds_a_rewritten_value(base, key, tmp_path):
    filled(base, key, tmp_path)
    base.store.db.execute("UPDATE readings SET temp_c = 30 WHERE day = ?", (NEXT_DAY,))
    result = base.audit()
    assert not result["ok"]
    assert (result["first_broken"], result["reason"], result["station"], result["day"]) == \
        (1, "reading_changed", "clay", NEXT_DAY)


def test_audit_finds_a_changed_ledger_entry(base, key, tmp_path):
    filled(base, key, tmp_path)
    payload = bytearray(base.store.db.execute("SELECT payload FROM ledger WHERE idx = 0").fetchone()[0])
    payload[60] ^= 1
    base.store.db.execute("UPDATE ledger SET payload = ? WHERE idx = 0", (bytes(payload),))
    assert base.audit()["reason"] == "entry_changed"


@pytest.mark.parametrize("sql, reason", [
    ("DELETE FROM readings WHERE day = '2024-06-15'", "reading_removed"),
    ("DELETE FROM ledger WHERE idx = 1", "entries_removed"),
])
def test_audit_finds_deleted_rows(base, key, tmp_path, sql, reason):
    filled(base, key, tmp_path)
    base.store.db.execute(sql)
    assert base.audit()["reason"] == reason


def rebuild_chain_with_a_false_value(store):
    """The strongest intruder: changes a signed record and recomputes every hash and the reading row."""
    rows = store.db.execute("SELECT idx, payload FROM ledger ORDER BY idx").fetchall()
    payload = bytearray(rows[0]["payload"])
    original = decode_reading(rec.decode(bytes(payload)).payload)
    payload[rec.HEADER_SIZE + 1:rec.HEADER_SIZE + 5] = int(30_000).to_bytes(4, "big", signed=True)
    previous = GENESIS
    for row in rows:
        data = bytes(payload) if row["idx"] == 0 else bytes(row["payload"])
        entry = _link(previous, row["idx"], data)
        store.db.execute("UPDATE ledger SET payload = ?, prev_hash = ?, entry_hash = ? WHERE idx = ?",
                         (data, previous, entry, row["idx"]))
        previous = entry
    store.db.execute("UPDATE readings SET temp_c = 30 WHERE ledger_index = 0")
    return original


def test_a_rebuilt_chain_is_found_by_the_head_kept_in_memory(base, key, tmp_path):
    filled(base, key, tmp_path)
    rebuild_chain_with_a_false_value(base.store)
    assert base.audit()["reason"] == "chain_replaced"


def test_a_chain_rebuilt_while_the_server_was_down_is_found_by_the_signatures(registry, key, tmp_path):
    path = tmp_path / "base.sqlite"
    first = filled(BaseStation(registry, store=Store(path)), key, tmp_path)
    rebuild_chain_with_a_false_value(first.store)
    first.store.db.close()

    second = BaseStation(registry, store=Store(path))
    assert (second.ledger["ok"], second.ledger["reason"], second.ledger["first_broken"]) == \
        (False, "signature_invalid", 0)
    second.audit()
    assert not second.ledger["ok"]         # the break stays visible


def test_foreign_signature_in_a_reading_is_rejected(base, keys, tmp_path):
    wrong = FileSecureElement.load(keys / "sensors" / "manhattan" / "station.key")
    raw = next_reading(wrong, CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, VALUES)
    assert base.handle(raw, 0).reason == "forged"
    assert stored(base) == []


def write_history(folder, lines=("2024-06-14,20,50,2,0,18",)):
    folder.mkdir()
    checksums = {}
    for station in STATIONS:
        content = ("date," + ",".join(VARIABLES) + "\n" + "\n".join(lines) + "\n").encode()
        (folder / f"{station.slug}.csv").write_bytes(content)
        checksums[f"{station.slug}.csv"] = hashlib.sha256(content).hexdigest()
    (folder / "manifest.json").write_text(json.dumps({"before": DEMO_START, "sha256": checksums}), encoding="utf-8")


def test_history_loads_once(tmp_path):
    folder = tmp_path / "history"
    write_history(folder)
    store = Store()
    assert load_history(store, folder) == len(STATIONS)
    assert load_history(store, folder) == len(STATIONS)


def test_history_refuses_the_future(tmp_path):
    folder = tmp_path / "history"
    write_history(folder, (f"{DEMO_START},20,50,2,0,18",))
    with pytest.raises(ValueError, match="on or after"):
        load_history(Store(), folder)


def test_history_refuses_a_changed_file(tmp_path):
    folder = tmp_path / "history"
    write_history(folder)
    with (folder / "clay.csv").open("a", encoding="utf-8") as file:
        file.write("2024-06-13,99,50,2,0,18\n")
    with pytest.raises(ValueError, match="checksum"):
        load_history(Store(), folder)


def test_station_file_keeps_empty_cells_missing(tmp_path):
    path = tmp_path / "station.csv"
    path.write_text("date,temp_c,rh_pct,wind_ms,precip_mm,solar_mj_m2\n2024-06-15,21.5,,2,0,\n", encoding="utf-8")
    assert load_station_file(path) == {"2024-06-15": [21.5, None, 2.0, 0.0, None]}


@pytest.mark.parametrize("last_day, clock_day, expected", [
    (None, "2024-07-10", "2024-07-10"),              # first start: joins the present day
    ("2024-07-01", "2024-07-10", "2024-07-10"),      # was switched off: did not measure the days between
    ("2024-07-10", "2024-07-10", "2024-07-11"),      # restarted on the same day: does not send it twice
])
def test_a_restarted_sensor_joins_the_present_day(last_day, clock_day, expected):
    assert first_day_to_send(last_day, clock_day) == expected


def test_a_reading_delivered_late_is_kept_and_flagged(base, key, tmp_path):
    state = SensorState(tmp_path / "s.json")
    base.clock.current = base.clock.current.fromisoformat("2024-06-25")
    verdict = base.handle(next_reading(key, CLAY.id, state, "2024-06-20", VALUES), 0)
    assert (verdict.decision, verdict.reason) == ("flag", "delayed")
    assert stored(base)[0]["decision"] == "flag"
    assert base.audit()["ok"]


def test_state_file_from_stage_one_still_loads(tmp_path):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"heartbeat": {"next_seq": 7, "prev_hash": "00" * 32}}), encoding="utf-8")
    state = SensorState(path)
    assert state.heartbeat.next_seq == 7 and state.reading.next_seq == 0 and state.last_day is None


def test_unsigned_type_cannot_enter(base, key):
    record = sign_record(key, rec.Record(CLAY.id, 0, 0, day_to_ts(DEMO_START), rec.ZERO_HASH,
                                         encode_reading(VALUES), type=rec.STATUS))
    assert base.handle(record.encode(), 0).reason == "unsupported_type"
