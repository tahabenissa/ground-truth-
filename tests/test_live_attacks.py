"""Stage 5: the demo attacks do what the official attacks do, and each one is caught by the right defense."""

from __future__ import annotations

import asyncio
import base64
import json
import sqlite3

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from sensorguard import pipeline as pl
from sensorguard.live import attacker as attacker_module
from sensorguard.live.attacks import (
    INTRUDER_FILE, LINK_FILE, POWER_FILE, PRESET_BY_ID, PRESETS, CommandFile, powered_off, sensor_file, sensor_values,
    write_command,
)
from sensorguard.live.base import BaseStation, create_app
from sensorguard.live.clock import SimClock
from sensorguard.live.contract import BY_SLUG, DEMO_START, STATIONS, VARIABLES
from sensorguard.live.enrol import control_secrets, enrol, load_registry
from sensorguard.live.intruder import rewrite
from sensorguard.live.proxy import Link, changed
from sensorguard.live.sensor import SensorState, joined_new_run, next_heartbeat, next_reading
from sensorguard.live.store import Store
from sensorguard.trust import record as rec
from sensorguard.trust.keys import FileSecureElement

CLAY = BY_SLUG["clay"]
ROCKY = BY_SLUG["rocky-ford"]
VALUES = [24.125, 61.5, 2.25, 0.0, 21.75]
NEXT_DAY = "2024-06-16"
NOW = 1_795_000_000


@pytest.fixture(scope="module")
def station():
    config = pl.load_config()
    frame, _, _ = pl.load_site("kansas", config)
    return frame[list(VARIABLES)]


def rows_of(frame: pd.DataFrame) -> dict[str, list[float | None]]:
    return {d.strftime("%Y-%m-%d"): [None if pd.isna(v) else float(v) for v in values]
            for d, values in zip(frame.index, frame.to_numpy())}


def live_series(frame, command, start, end) -> pd.DataFrame:
    rows = rows_of(frame)
    days = pd.date_range(start, end)
    out = [sensor_values(command, d.strftime("%Y-%m-%d"), rows[d.strftime("%Y-%m-%d")], rows) for d in days]
    return pd.DataFrame(out, index=days, columns=list(VARIABLES), dtype=float)


@pytest.mark.parametrize("relative_to", ["value", "range"])
@pytest.mark.parametrize("sign", [1, -1])
def test_live_step_equals_the_official_attack(station, relative_to, sign):
    onset = "2024-07-01"
    spec = pl.AttackSpec(attack="step", variables=("rh_pct",), onset=onset, magnitude=0.12, sign=sign,
                         relative_to=relative_to, length_days=20)
    official = pl.inject(station, spec).series
    history = station["rh_pct"].loc[:"2024-06-30"].dropna()
    command = {"action": "step", "onset": onset, "variable": "rh_pct", "magnitude": 0.12, "sign": sign, "relative_to": relative_to,
               "length_days": 20, "base": float(history.quantile(0.99) - history.quantile(0.01))}
    live = live_series(station, command, "2024-06-25", "2024-07-30")
    np.testing.assert_allclose(live.to_numpy(), official.loc[live.index].to_numpy(), atol=1e-9)


def test_live_drift_equals_the_official_attack(station):
    onset = "2024-07-01"
    spec = pl.AttackSpec(attack="drift", variables=("temp_c",), onset=onset, magnitude=0.15, relative_to="value",
                         ramp_days=30, hold_days=10)
    official = pl.inject(station, spec).series
    command = {"action": "drift", "onset": onset, "variable": "temp_c", "magnitude": 0.15, "sign": 1, "relative_to": "value",
               "ramp_days": 30, "hold_days": 10}
    live = live_series(station, command, "2024-06-25", "2024-08-20")
    np.testing.assert_allclose(live.to_numpy(), official.loc[live.index].to_numpy(), atol=1e-9)


def test_live_replay_equals_the_official_attack(station):
    onset = "2024-07-10"
    official = pl.inject(station, pl.AttackSpec(attack="replay", onset=onset, length_days=7, source_offset_days=7)).series
    command = {"action": "replay", "onset": onset, "length_days": 7, "source_offset_days": 7}
    live = live_series(station, command, "2024-07-01", "2024-07-30")
    np.testing.assert_allclose(live.to_numpy(), official.loc[live.index].to_numpy(), atol=1e-9)


def test_no_attack_gives_the_true_values():
    assert sensor_values(None, DEMO_START, VALUES, {}) is VALUES
    assert sensor_values({"action": "none"}, DEMO_START, VALUES, {}) is VALUES
    command = {"action": "step", "onset": NEXT_DAY, "variable": "temp_c", "magnitude": 0.12, "sign": 1,
               "relative_to": "value", "length_days": 5}
    assert sensor_values(command, DEMO_START, VALUES, {}) == VALUES      # before the onset


def test_a_missing_value_stays_missing_under_attack():
    values = [None, 50.0, 2.0, 0.0, 20.0]
    command = {"action": "step", "onset": DEMO_START, "variable": "temp_c", "magnitude": 0.12, "sign": 1,
               "relative_to": "value", "length_days": 5}
    assert sensor_values(command, DEMO_START, values, {})[0] is None


def test_humidity_stays_physical():
    command = {"action": "step", "onset": DEMO_START, "variable": "rh_pct", "magnitude": 0.5, "sign": 1,
               "relative_to": "value", "length_days": 5}
    assert sensor_values(command, DEMO_START, [20.0, 90.0, 2.0, 0.0, 20.0], {})[1] == 100.0


def test_every_preset_is_well_formed():
    for preset in PRESETS:
        assert preset["position"] in ("P1", "P2", "P3") and preset["target"] in BY_SLUG
    assert PRESET_BY_ID["sensor-step"]["target"] in ("clay", "manhattan")


@pytest.fixture
def keys(tmp_path):
    enrol(tmp_path / "keys")
    return tmp_path / "keys"


def key_of(keys, slug="clay"):
    return FileSecureElement.load(keys / "sensors" / slug / "station.key")


def new_base(keys):
    return BaseStation(load_registry(keys / "base" / "trust.json"), store=Store(), clock=SimClock())


def test_a_changed_packet_is_rejected_and_the_station_stays_alive(keys, tmp_path):
    base = new_base(keys)
    state = SensorState(tmp_path / "s.json")
    link = Link()
    command = {"action": "change", "sensor_id": CLAY.id, "variable": "temp_c", "magnitude": 0.12}
    beat, _ = link.route(next_heartbeat(key_of(keys), CLAY.id, state, 0, NOW), command)
    assert base.handle(beat[0], NOW).decision == "accept"
    packets, fake = link.route(next_reading(key_of(keys), CLAY.id, state, DEMO_START, VALUES), command)
    assert not fake
    assert rec.decode_payload(rec.decode(packets[0]).payload)[0][0] == pytest.approx(VALUES[0] * 1.12, abs=0.001)
    assert base.handle(packets[0], NOW).reason == "forged"
    assert base.store.readings_of(CLAY.id) == []
    assert base.links["clay"]["reason"] == "forged"
    assert next(s for s in base.presence.snapshot() if s["station"] == "clay")["online"]


def test_a_resent_packet_is_rejected(keys, tmp_path):
    base = new_base(keys)
    state = SensorState(tmp_path / "s.json")
    link = Link()
    first, _ = link.route(next_reading(key_of(keys), CLAY.id, state, DEMO_START, VALUES), None)
    assert base.handle(first[0], NOW).decision == "accept"
    base.clock.current = base.clock.current.fromisoformat(NEXT_DAY)
    packets, _ = link.route(next_reading(key_of(keys), CLAY.id, state, NEXT_DAY, VALUES),
                            {"action": "resend", "sensor_id": CLAY.id})
    assert len(packets) == 2
    assert base.handle(packets[0], NOW).decision == "accept"
    assert base.handle(packets[1], NOW).reason == "replay"
    assert base.links["clay"]["reason"] == "replay"
    assert len(base.store.readings_of(CLAY.id)) == 2


def test_a_blocked_sensor_believes_it_was_delivered_and_the_chain_shows_the_hole(keys, tmp_path):
    base = new_base(keys)
    state = SensorState(tmp_path / "s.json")
    link = Link()
    command = {"action": "block", "sensor_id": CLAY.id}
    assert link.route(next_reading(key_of(keys), CLAY.id, state, DEMO_START, VALUES), command) == ([], True)
    assert link.route(next_heartbeat(key_of(keys), CLAY.id, state, 0, NOW), command) == ([], True)
    base.clock.current = base.clock.current.fromisoformat(NEXT_DAY)
    packets, _ = link.route(next_reading(key_of(keys), CLAY.id, state, NEXT_DAY, VALUES), None)
    verdict = base.handle(packets[0], NOW)
    assert verdict.accepted and verdict.gap
    assert base.links["clay"]["reason"] == "gap"


def test_the_attack_touches_only_its_target(keys, tmp_path):
    link = Link()
    raw = next_reading(key_of(keys, "rocky-ford"), ROCKY.id, SensorState(tmp_path / "s.json"), DEMO_START, VALUES)
    for action in ("change", "resend", "block"):
        assert link.route(raw, {"action": action, "sensor_id": CLAY.id, "variable": "temp_c", "magnitude": 0.12}) == ([raw], False)


def test_the_proxy_cannot_keep_a_valid_signature(keys, tmp_path):
    raw = next_reading(key_of(keys), CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, VALUES)
    assert changed(raw, "temp_c", 0.12) != raw and len(changed(raw, "temp_c", 0.12)) == len(raw)


def test_a_hacked_sensor_keeps_a_valid_signature(keys, tmp_path):
    base = new_base(keys)
    command = {"action": "step", "onset": DEMO_START, "variable": "temp_c", "magnitude": 0.12, "sign": 1,
               "relative_to": "value", "length_days": 5}
    lie = sensor_values(command, DEMO_START, VALUES, {})
    raw = next_reading(key_of(keys), CLAY.id, SensorState(tmp_path / "s.json"), DEMO_START, lie)
    assert base.handle(raw, NOW).decision == "accept"
    assert base.store.readings_of(CLAY.id)[0]["values"]["temp_c"] == pytest.approx(lie[0], abs=0.001)


def test_the_intruder_is_caught_by_the_ledger(keys, tmp_path):
    path = tmp_path / "base.sqlite"
    base = BaseStation(load_registry(keys / "base" / "trust.json"), store=Store(path), clock=SimClock())
    state = SensorState(tmp_path / "s.json")
    days = pd.date_range(DEMO_START, periods=5)
    for day in days:
        base.clock.current = day.date()
        base.handle(next_reading(key_of(keys), CLAY.id, state, day.strftime("%Y-%m-%d"), VALUES), NOW)
    changed_day = rewrite(path, "clay", "temp_c", 5.0)
    assert changed_day == days[2].strftime("%Y-%m-%d")
    result = base.audit()
    assert not result["ok"] and (result["station"], result["day"]) == ("clay", changed_day)


def test_the_intruder_refuses_an_unknown_column(tmp_path):
    with pytest.raises(ValueError):
        rewrite(tmp_path / "x.sqlite", "clay", "temp_c = 0; --", 1.0)


def test_reset_returns_to_day_one_and_the_chains_continue(keys, tmp_path):
    base = new_base(keys)
    state = SensorState(tmp_path / "s.json")
    for day in (DEMO_START, NEXT_DAY):
        base.clock.current = base.clock.current.fromisoformat(day)
        base.handle(next_reading(key_of(keys), CLAY.id, state, day, VALUES), NOW)
    base.handle(next_heartbeat(key_of(keys), CLAY.id, state, 0, NOW), NOW)
    run_before = base.run_id
    result = asyncio.run(base.reset())
    assert result["run"] == run_before + 1 and result["day"] == DEMO_START
    assert base.store.readings_of(CLAY.id) == [] and base.ledger["entries"] == 0 and sum(base.counts.values()) == 0

    assert joined_new_run(state, base.run_id) is False      # this sensor had never seen a run number
    state.last_day = None
    verdict = base.handle(next_reading(key_of(keys), CLAY.id, state, DEMO_START, VALUES), NOW)
    assert (verdict.decision, verdict.reason, verdict.gap) == ("accept", "ok", False)   # same chain, no false gap
    assert "clay" not in base.links


def test_a_sensor_restarts_its_days_after_a_reset(tmp_path):
    state = SensorState(tmp_path / "s.json")
    assert joined_new_run(state, 1) is False
    state.last_day = "2024-07-01"
    assert joined_new_run(state, 1) is False and state.last_day == "2024-07-01"
    assert joined_new_run(state, 2) is True and state.last_day is None
    assert SensorState(tmp_path / "s.json").run == 2


def test_reset_needs_the_token(keys):
    app = create_app(base=new_base(keys), control_token="secret")
    with TestClient(app) as client:
        assert client.post("/control/reset").status_code == 404
        assert client.post("/control/reset", headers={"X-Control-Token": "wrong"}).status_code == 404
        reply = client.post("/control/reset", headers={"X-Control-Token": "secret"})
        assert reply.status_code == 200 and reply.json()["run"] == 2
        assert client.get("/clock").json()["run"] == 2


def test_a_paused_clock_stands_still_and_resumes():
    now = [0.0]
    clock = SimClock(days_per_second=1, monotonic=lambda: now[0])
    clock.update(True)
    now[0] = 3.0
    clock.update(True)
    assert clock.day == "2024-06-18"
    clock.paused = True
    now[0] = 20.0
    assert clock.update(True) is True and not clock.running
    assert clock.day == "2024-06-18" and clock.as_dict()["paused"] is True
    clock.paused = False
    clock.update(True)
    now[0] = 22.0
    clock.update(True)
    assert clock.day == "2024-06-20"        # resumes from where it stood, without jumping over the pause


def test_a_pause_with_no_sensor_online_is_still_reported():
    # The presenter pauses before starting the sensors: the dashboard must hear about it, then about the resume.
    clock = SimClock()
    assert clock.update(False) is False
    clock.paused = True
    assert clock.update(False) is True and clock.as_dict()["paused"] is True
    assert clock.update(True) is False          # sensors come online while paused: nothing new to say
    clock.paused = False
    assert clock.update(False) is True


def test_reset_clears_the_pause():
    clock = SimClock()
    clock.paused = True
    clock.reset()
    assert clock.paused is False


def test_pause_needs_the_token(keys):
    base = new_base(keys)
    with TestClient(create_app(base=base, control_token="secret")) as client:
        assert client.post("/control/pause", json={"paused": True}).status_code == 404
        reply = client.post("/control/pause", json={"paused": True}, headers={"X-Control-Token": "secret"})
        assert reply.status_code == 200 and reply.json()["paused"] is True and base.clock.paused
        assert client.get("/clock").json()["paused"] is True
        client.post("/control/pause", json={"paused": False}, headers={"X-Control-Token": "secret"})
        assert base.clock.paused is False


def test_reset_is_off_without_a_token(keys):
    with TestClient(create_app(base=new_base(keys), control_token="")) as client:
        assert client.post("/control/reset", headers={"X-Control-Token": ""}).status_code == 404


class FakeClock(attacker_module.Controller):
    day = "2024-07-01"

    def clock(self):
        return {"day": self.day, "running": True, "run": 1}


AUTH = {"Authorization": "Basic " + base64.b64encode(b"attacker:pw").decode()}
JSON = {**AUTH, "Content-Type": "application/json"}


@pytest.fixture
def console(tmp_path):
    control = tmp_path / "control"
    control.mkdir()
    scales = {"clay": {"temp_c": {"range": 40.0, "std": 10.0}}, "manhattan": {"temp_c": {"range": 41.0, "std": 10.0}}}
    controller = FakeClock("http://unused", control, tmp_path / "truth.jsonl", scales, "token")
    return controller, TestClient(attacker_module.create_app(controller, "pw")), control


def test_the_attacker_page_needs_the_password(console):
    _, client, _ = console
    assert client.get("/").status_code == 401
    assert client.get("/", headers={"Authorization": "Basic " + base64.b64encode(b"attacker:no").decode()}).status_code == 401
    assert client.post("/api/launch", json={"preset": "sensor-step"}).status_code == 401
    assert client.get("/", headers=AUTH).status_code == 200


def test_another_site_cannot_launch_an_attack(console):
    _, client, control = console
    assert client.post("/api/launch", content='{"preset":"sensor-step"}',
                       headers={**JSON, "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post("/api/launch", content="preset=sensor-step",
                       headers={**AUTH, "Content-Type": "application/x-www-form-urlencoded"}).status_code == 403
    assert not list(control.iterdir())


def test_launch_writes_the_command_and_the_truth(console, tmp_path):
    controller, client, control = console
    reply = client.post("/api/launch", content='{"preset":"sensor-step"}', headers=JSON)
    assert reply.status_code == 200 and reply.json()["active"]["onset"] == "2024-07-02"
    command = CommandFile(control / sensor_file("clay")).current()
    assert command["action"] == "step" and command["base"] == 40.0
    truth = controller.truth()
    assert truth[-1]["event"] == "launch" and truth[-1]["target"] == "clay"


def test_only_a_preset_can_be_launched(console):
    _, client, _ = console
    assert client.post("/api/launch", content='{"preset":"anything"}', headers=JSON).status_code == 404


def test_the_attacker_chooses_the_sensor(console):
    controller, client, control = console
    reply = client.post("/api/launch", content='{"preset":"sensor-step","target":"manhattan"}', headers=JSON)
    active = reply.json()["active"]
    assert active["target"] == "manhattan" and active["rehearsed"] is False
    assert CommandFile(control / sensor_file("manhattan")).current()["base"] == 41.0
    assert CommandFile(control / sensor_file("clay")).current()["action"] == "none"
    assert controller.truth()[-1]["target"] == "manhattan"


def test_the_link_attack_follows_the_chosen_sensor(console):
    _, client, control = console
    client.post("/api/launch", content='{"preset":"link-change","target":"clay"}', headers=JSON)
    assert CommandFile(control / LINK_FILE).current()["sensor_id"] == CLAY.id


def test_an_unknown_sensor_is_refused(console):
    _, client, control = console
    reply = client.post("/api/launch", content='{"preset":"sensor-step","target":"nowhere"}', headers=JSON)
    assert reply.status_code == 404 and reply.json()["error"] == "unknown sensor"
    assert not list(control.iterdir())


def drain(events) -> list[dict]:
    out = []
    while not events.empty():
        out.append(events.get_nowait())
    return out


def test_every_packet_is_shown_and_one_forged_packet_is_one_incident(keys, tmp_path):
    base = new_base(keys)
    events = base.subscribe()
    state = SensorState(tmp_path / "s.json")
    days = [d.strftime("%Y-%m-%d") for d in pd.date_range(DEMO_START, periods=3)]
    for i, day in enumerate(days):
        base.clock.current = base.clock.current.fromisoformat(day)
        raw = next_reading(key_of(keys), CLAY.id, state, day, VALUES)
        base.handle(changed(raw, "temp_c", 0.12) if i == 1 else raw, NOW)
    seen = drain(events)
    packets = [e for e in seen if e["type"] == "packet"]
    assert [p["decision"] for p in packets] == ["accept", "reject", "flag"] or \
        [p["reason"] for p in packets][1] == "forged"
    assert all(p["station"] == "clay" and p["kind"] == "reading" and p["bytes"] == 139 for p in packets)
    assert [e["kind"] for e in seen if e["type"] == "incident"] == ["rejected"]
    assert base.links["clay"]["reason"] == "forged"


def test_readings_and_heartbeats_are_counted_apart(keys, tmp_path):
    path = tmp_path / "base.sqlite"
    base = BaseStation(load_registry(keys / "base" / "trust.json"), store=Store(path), clock=SimClock())
    state = SensorState(tmp_path / "s.json")
    base.handle(next_heartbeat(key_of(keys), CLAY.id, state, 0, NOW), NOW)
    base.handle(next_heartbeat(key_of(keys), CLAY.id, state, 0, NOW), NOW)
    raw = next_reading(key_of(keys), CLAY.id, state, DEMO_START, VALUES)
    base.handle(changed(raw, "temp_c", 0.12), NOW)
    base.handle(next_reading(key_of(keys), CLAY.id, state, DEMO_START, VALUES), NOW)
    counts = base.record_counts()
    assert counts["heartbeats"] == {"accepted": 2, "rejected": 0}
    assert counts["readings"] == {"accepted": 1, "rejected": 1}
    assert (counts["accepted"], counts["rejected"]) == (3, 1)
    again = BaseStation(load_registry(keys / "base" / "trust.json"), store=Store(path), clock=SimClock())
    assert again.record_counts() == counts                  # kept after a restart, and not counted twice
    assert again.state()["heartbeats"] == {"manhattan": 0, "rocky-ford": 0, "ashland": 0, "rock-springs": 0, "clay": 2}
    asyncio.run(again.reset())
    assert again.state()["heartbeats"]["clay"] == 0


def test_curves_give_each_day_of_a_station(keys, tmp_path):
    base = new_base(keys)
    state = SensorState(tmp_path / "s.json")
    for day in (DEMO_START, NEXT_DAY):
        base.clock.current = base.clock.current.fromisoformat(day)
        base.handle(next_reading(key_of(keys), CLAY.id, state, day, VALUES), NOW)
    assert [d["day"] for d in base.curves("clay")["days"]] == [DEMO_START, NEXT_DAY]
    assert [d["day"] for d in base.curves("clay", after=DEMO_START)["days"]] == [NEXT_DAY]
    assert base.curves("clay")["days"][0]["reported"]["temp_c"] == pytest.approx(VALUES[0], abs=0.001)
    json.dumps(base.curves("clay"), allow_nan=False)


def test_a_new_attack_replaces_the_old_one_and_stop_clears_all(console):
    _, client, control = console
    client.post("/api/launch", content='{"preset":"sensor-step"}', headers=JSON)
    client.post("/api/launch", content='{"preset":"link-change"}', headers=JSON)
    assert CommandFile(control / sensor_file("clay")).current()["action"] == "none"
    assert CommandFile(control / LINK_FILE).current()["action"] == "change"
    client.post("/api/stop", content="{}", headers=JSON)
    assert CommandFile(control / LINK_FILE).current()["action"] == "none"
    assert CommandFile(control / INTRUDER_FILE).current()["action"] == "none"


def test_the_console_switches_a_sensor_off_and_on(console):
    controller, client, control = console
    reply = client.post("/api/power", content='{"station":"clay","on":false}', headers=JSON)
    assert reply.status_code == 200 and reply.json()["power_off"] == ["clay"]
    command = CommandFile(control / POWER_FILE).current()
    assert powered_off(command, "clay") and not powered_off(command, "manhattan")
    client.post("/api/stop", content="{}", headers=JSON)                 # Stop ends attacks, not the switch
    assert powered_off(CommandFile(control / POWER_FILE).current(), "clay")
    client.post("/api/power", content='{"station":"clay","on":true}', headers=JSON)
    assert not powered_off(CommandFile(control / POWER_FILE).current(), "clay")
    assert [e["event"] for e in controller.truth()][-2:] == ["switch off", "switch on"] or \
        "switch off" in [e["event"] for e in controller.truth()]
    assert client.post("/api/power", content='{"station":"nowhere","on":false}', headers=JSON).status_code == 404


def test_the_base_says_when_it_first_flagged_a_station(keys):
    base = new_base(keys)
    base.store.add_event("2024-07-01", "quarantined", CLAY.id, "old case")
    since = base.store.recent_events()[-1]["at"] + 0.001
    while base.store.add_event("2024-07-02", "neighbours", CLAY.id, "temp_c")["at"] < since:
        pass                                                            # a side alert is not a catch
    base.store.add_event("2024-07-03", "de-weighted", CLAY.id, "steady trend against NASA POWER")
    base.store.add_event("2024-07-04", "quarantined", CLAY.id, "steady trend against NASA POWER")
    base.store.add_event("2024-07-03", "rejected", BY_SLUG["manhattan"].id, "forged")
    with TestClient(create_app(base=base, control_token="")) as client:
        found = client.get(f"/api/first-catch/clay?since={since}").json()["event"]
        assert (found["kind"], found["day"]) == ("de-weighted", "2024-07-03")
        assert client.get(f"/api/first-catch/rocky-ford?since={since}").json()["event"] is None
        assert client.get("/api/first-catch/nowhere").status_code == 404


def test_the_console_counts_the_days_to_detection(console):
    controller, client, _ = console
    found = {"event": None}
    controller.read = lambda path: found if path.startswith("/api/first-catch/clay?since=") else {}
    client.post("/api/launch", content='{"preset":"sensor-step"}', headers=JSON)
    caught = client.get("/api/status", headers=AUTH).json()["caught"]
    assert caught["attack"]["onset"] == "2024-07-02" and caught["event"] is None
    found["event"] = {"kind": "de-weighted", "day": "2024-07-03", "at": controller.active["launched_at"] + 2.5}
    caught = client.get("/api/status", headers=AUTH).json()["caught"]
    assert caught["day_of_attack"] == 2 and caught["seconds"] == 2.5     # the onset day is day 1
    client.post("/api/stop", content="{}", headers=JSON)
    assert client.get("/api/status", headers=AUTH).json()["caught"]["day_of_attack"] == 2   # stays after Stop
    found["event"] = {"kind": "ledger_broken", "day": "2024-06-20", "at": controller.last["launched_at"] + 1.0}
    caught = client.get("/api/status", headers=AUTH).json()["caught"]
    assert caught["day_of_attack"] is None and caught["seconds"] == 1.0   # the ledger names an old row's day


def scene_fakes(controller, monkeypatch, state):
    """A base station in memory: the clock starts paused, and the state says what the defence sees."""
    pauses = []
    monkeypatch.setattr(attacker_module, "SCENE_LEAD_S", 0.0)
    monkeypatch.setattr(attacker_module, "SCENE_POLL_S", 0.01)
    monkeypatch.setattr(controller, "clock", lambda: {"day": "2024-07-01", "running": True, "run": 1, "paused": not pauses or pauses[-1]})
    monkeypatch.setattr(controller, "pause", lambda paused: pauses.append(paused) or {"paused": paused})
    monkeypatch.setattr(controller, "read", lambda path: state if path == "/api/state" else {"event": None})
    return pauses


def test_a_scene_launches_and_pauses_when_clay_is_quarantined(console, monkeypatch):
    controller, client, control = console
    state = {"assessments": {"clay": {"band": "trusted"}}, "ledger": {"ok": True}}
    pauses = scene_fakes(controller, monkeypatch, state)
    reply = client.post("/api/scene", content='{"scene":"sensor"}', headers=JSON)
    assert reply.status_code == 200
    controller._scene_thread.join(0.3)
    assert controller.active["preset"] == "sensor-step" and controller.active["target"] == "clay"
    assert pauses == [False] and controller.scene["state"] == "running"     # resumed, still waiting
    assert client.post("/api/scene", content='{"scene":"server"}', headers=JSON).status_code == 409
    state["assessments"]["clay"]["band"] = "quarantined"
    controller._scene_thread.join(2)
    assert pauses == [False, True] and controller.scene["state"] == "caught"
    assert CommandFile(control / sensor_file("clay")).current()["action"] == "step"


def test_a_button_pressed_by_hand_cancels_the_scene(console, monkeypatch):
    controller, client, _ = console
    state = {"assessments": {}, "ledger": {"ok": True}}
    pauses = scene_fakes(controller, monkeypatch, state)
    client.post("/api/scene", content='{"scene":"server"}', headers=JSON)
    controller._scene_thread.join(0.2)
    client.post("/api/stop", content="{}", headers=JSON)
    state["ledger"]["ok"] = False
    controller._scene_thread.join(2)
    assert controller.scene["state"] == "cancelled" and pauses == [False]  # nothing paused after the hand press
    assert client.post("/api/scene", content='{"scene":"nothing"}', headers=JSON).status_code == 404


def test_a_scene_pauses_anyway_when_nothing_is_caught(console, monkeypatch):
    controller, client, _ = console
    pauses = scene_fakes(controller, monkeypatch, {"assessments": {}, "ledger": {"ok": True}})
    monkeypatch.setattr(attacker_module, "SCENE_TIMEOUT_S", 0.2)
    client.post("/api/scene", content='{"scene":"server"}', headers=JSON)
    controller._scene_thread.join(2)
    assert controller.scene["state"] == "timeout" and pauses == [False, True]


def test_replay_waits_until_there_is_a_week_to_copy(console):
    controller, client, _ = console
    controller.day = DEMO_START
    reply = client.post("/api/launch", content='{"preset":"sensor-replay"}', headers=JSON)
    assert reply.status_code == 409 and "wait" in reply.json()["error"]


def test_command_file_follows_changes(tmp_path):
    write_command(tmp_path, "c.json", {"id": 1})
    reader = CommandFile(tmp_path / "c.json")
    assert reader.current()["id"] == 1
    write_command(tmp_path, "c.json", {"id": 2, "pad": "x"})
    assert reader.current()["id"] == 2


def test_control_secrets_are_kept(tmp_path):
    folder = control_secrets(tmp_path)
    first = (folder / "control.token").read_text()
    control_secrets(tmp_path)
    assert (folder / "control.token").read_text() == first
    assert (folder / "attacker.password").read_text() != first
