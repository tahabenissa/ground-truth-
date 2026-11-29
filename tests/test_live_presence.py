"""Stage 1 of the live network: a signed heartbeat means green, a goodbye or silence means gray."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from sensorguard.live.base import BaseStation, create_app
from sensorguard.live.contract import ALIVE, BY_SLUG, GOODBYE, STATIONS
from sensorguard.live.enrol import enrol, load_registry
from sensorguard.live.presence import Presence
from sensorguard.live.sensor import SensorState, next_heartbeat
from sensorguard.trust import record as rec
from sensorguard.trust.keys import FileSecureElement, sign_record

NOW = 1_795_000_000
CLAY = BY_SLUG["clay"]


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def keys(tmp_path):
    enrol(tmp_path / "keys")
    return tmp_path / "keys"


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def base(keys, clock):
    return BaseStation(load_registry(keys / "base" / "trust.json"), Presence(STATIONS, 3.0, clock, clock))


def station_key(keys, slug="clay"):
    return FileSecureElement.load(keys / "sensors" / slug / "station.key")


def online(base, slug="clay"):
    return next(s for s in base.presence.snapshot() if s["station"] == slug)["online"]


def beat(keys, state, status=ALIVE, now=NOW):
    return next_heartbeat(station_key(keys), CLAY.id, state, status, now)


def test_enrol_keeps_private_keys_out_of_the_base_folder(keys):
    assert (keys / "root" / "root.key").exists()
    assert [p.name for p in (keys / "base").iterdir()] == ["trust.json"]
    assert len(list((keys / "sensors").iterdir())) == len(STATIONS)
    with pytest.raises(FileExistsError):
        enrol(keys)


def test_registry_refuses_a_tampered_certificate(keys):
    path = keys / "base" / "trust.json"
    text = path.read_text(encoding="utf-8")
    other = station_key(keys, "manhattan").public_key().hex()
    path.write_text(text.replace(station_key(keys).public_key().hex(), other), encoding="utf-8")
    with pytest.raises(ValueError):
        load_registry(path)


def test_heartbeat_turns_online_and_goodbye_turns_offline(base, keys, tmp_path):
    state = SensorState(tmp_path / "s.json")
    assert not online(base)
    assert base.handle(beat(keys, state), NOW).decision == "accept"
    assert online(base)
    assert base.handle(beat(keys, state, GOODBYE), NOW).decision == "accept"
    assert not online(base)
    assert next(s for s in base.presence.snapshot() if s["station"] == "clay")["reason"] == "goodbye"


def test_silence_turns_offline_after_the_timeout(base, keys, clock, tmp_path):
    base.handle(beat(keys, SensorState(tmp_path / "s.json")), NOW)
    clock.t += 3.0
    base.tick()
    assert online(base)
    clock.t += 0.1
    base.tick()
    assert not online(base)
    assert next(s for s in base.presence.snapshot() if s["station"] == "clay")["reason"] == "silence"


def test_restart_continues_the_sequence(base, keys, tmp_path):
    path = tmp_path / "s.json"
    first = SensorState(path)
    base.handle(beat(keys, first), NOW)
    base.handle(beat(keys, first, GOODBYE), NOW)

    restarted = SensorState(path)
    assert restarted.heartbeat.next_seq == 2
    verdict = base.handle(beat(keys, restarted, now=NOW + 5), NOW + 5)
    assert (verdict.decision, verdict.reason) == ("accept", "ok")
    assert online(base)


def test_state_is_saved_before_the_record_can_leave(keys, tmp_path):
    path = tmp_path / "s.json"
    beat(keys, SensorState(path))
    assert SensorState(path).heartbeat.next_seq == 1


def test_forged_heartbeat_does_not_turn_green(base, keys, tmp_path):
    state = SensorState(tmp_path / "s.json")
    wrong_key = station_key(keys, "manhattan")
    forged = next_heartbeat(wrong_key, CLAY.id, state, ALIVE, NOW)
    verdict = base.handle(forged, NOW)
    assert (verdict.decision, verdict.reason) == ("reject", "forged")
    assert not online(base)


def test_changed_heartbeat_is_rejected(base, keys, tmp_path):
    raw = bytearray(beat(keys, SensorState(tmp_path / "s.json")))
    raw[rec.HEADER_SIZE] ^= GOODBYE         # flip the status byte on the way
    assert base.handle(bytes(raw), NOW).reason == "forged"
    assert not online(base)


def test_replayed_heartbeat_cannot_revive_a_stopped_station(base, keys, tmp_path):
    state = SensorState(tmp_path / "s.json")
    old = beat(keys, state)
    base.handle(old, NOW)
    base.handle(beat(keys, state, GOODBYE), NOW)
    assert base.handle(old, NOW + 1).reason == "replay"
    assert not online(base)


def test_held_back_heartbeat_is_not_proof_of_life(base, keys, tmp_path):
    held = beat(keys, SensorState(tmp_path / "s.json"), now=NOW)
    verdict = base.handle(held, NOW + 60)
    assert verdict.decision == "flag"
    assert not online(base)


def test_held_back_goodbye_cannot_switch_off_a_station(base, keys, tmp_path):
    state = SensorState(tmp_path / "s.json")
    base.handle(beat(keys, state), NOW)
    held = beat(keys, state, GOODBYE, NOW)
    assert base.handle(held, NOW + 60).decision == "flag"
    assert online(base)


def test_heartbeat_with_values_is_refused(base, keys):
    record = sign_record(station_key(keys), rec.Record(CLAY.id, 0, 0, NOW, rec.ZERO_HASH,
                                                       rec.encode_payload([1.0], ALIVE), type=rec.HEARTBEAT))
    assert base.handle(record.encode(), NOW).reason == "malformed"
    assert not online(base)


def test_reading_cannot_act_as_a_heartbeat(base, keys):
    record = sign_record(station_key(keys), rec.Record(CLAY.id, 0, 0, NOW, rec.ZERO_HASH,
                                                       rec.encode_payload([], ALIVE), type=rec.READING))
    assert base.handle(record.encode(), NOW).decision == "reject"
    assert not online(base)


def test_http_routes(keys, tmp_path, monkeypatch):
    import sensorguard.live.base as module

    monkeypatch.setattr(module.time, "time", lambda: NOW)
    app = create_app(keys / "base" / "trust.json", db_file=":memory:")
    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        page = client.get("/")
        assert page.status_code == 200 and "SensorGuard" in page.text
        assert "default-src 'self'" in page.headers["content-security-policy"]
        assert client.get("/static/app.js").status_code == 200
        assert client.get("/docs").status_code == 404

        reply = client.post("/ingest", content=beat(keys, SensorState(tmp_path / "s.json")))
        assert reply.status_code == 200
        state = client.get("/api/state").json()
        assert next(s for s in state["stations"] if s["station"] == "clay")["online"] is True
        assert state["records"]["accepted"] == 1

        assert client.post("/ingest", content=b"junk").status_code == 400
        assert client.post("/ingest", content=b"x" * 5000).status_code == 413
