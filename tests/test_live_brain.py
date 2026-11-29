"""Stage 3: the live brain must give what file mode gives, day by day, and must never use a later day."""

from __future__ import annotations

import warnings
from pathlib import Path, PurePath

import numpy as np
import pandas as pd
import pytest

from sensorguard import assess as file_mode
from sensorguard import pipeline as pl
from sensorguard.detect import statistical
from sensorguard.detect.trust_score import trust_series
from sensorguard.eval.trust_eval import load_trust_config
from sensorguard.live import farm
from sensorguard.live.base import BaseStation
from sensorguard.live.brain import (
    MONITORED, VARIABLES, ModelPack, StationBrain, detector_config, portable, trust_with_holds,
)
from sensorguard.live.clock import SimClock
from sensorguard.live.contract import BY_SLUG, DEMO_START
from sensorguard.live.enrol import enrol, load_registry
from sensorguard.live.sensor import SensorState, next_reading
from sensorguard.live.store import Store
from sensorguard.processing.detector_s.base import load_detector_config
from sensorguard.trust.keys import FileSecureElement

SPLIT = {"train_start": "2021-01-01", "train_end": "2023-12-31",
         "validation_start": "2024-01-01", "validation_end": "2024-12-31"}
LIVE_FROM = "2024-06-15"
LIVE_TO = "2024-08-15"


@pytest.fixture(scope="module")
def kansas():
    warnings.filterwarnings("ignore")
    config = pl.load_config()
    station, power, (lat, lon) = pl.load_site("kansas", config)
    return station[VARIABLES], power[VARIABLES], lat, lon, config


@pytest.fixture(scope="module")
def pack(kansas):
    station, power, lat, lon, config = kansas
    prep = {**config, "variables": {v: s for v, s in config["variables"].items() if v in VARIABLES}, "split": dict(SPLIT)}
    detectors = detector_config(load_detector_config())
    fitted = pl.prepare(station, power, prep)
    model = statistical.fit(fitted.reference, station, SPLIT, detectors)
    return ModelPack("manhattan", lat, lon, power, fitted.calibration, prep, detectors, model, load_trust_config())


def new_brain(pack) -> StationBrain:
    saved = file_mode.load_fusion()["s_only"]
    return StationBrain(pack, saved["model"], saved["bands"])


def rows(frame: pd.DataFrame, end: str) -> dict[str, list[float | None]]:
    part = frame.loc[:pd.Timestamp(end) - pd.Timedelta(days=1)]
    return {d.strftime("%Y-%m-%d"): [None if pd.isna(v) else float(v) for v in values]
            for d, values in zip(part.index, part[VARIABLES].to_numpy())}


def values_of(frame: pd.DataFrame, day: pd.Timestamp) -> list[float | None]:
    return [None if pd.isna(v) else float(v) for v in frame.loc[day, VARIABLES].to_numpy()]


def run_live(pack, series: pd.DataFrame) -> pd.DataFrame:
    brain = new_brain(pack)
    brain.load(rows(series, LIVE_FROM))
    out = {}
    for day in pd.date_range(LIVE_FROM, LIVE_TO):
        result = brain.step(day.strftime("%Y-%m-%d"), values_of(series, day))
        out[day] = (result["probability"], result["trust"], result["band"])
    return pd.DataFrame.from_dict(out, orient="index", columns=["probability", "trust", "band"])


def assert_same_as_file_mode(live: pd.DataFrame, reference: file_mode.Assessment) -> None:
    days = live.index
    np.testing.assert_allclose(live["probability"], reference.probability.loc[days], atol=1e-9)
    np.testing.assert_allclose(live["trust"], reference.trust.loc[days], atol=1e-9)
    assert list(live["band"]) == list(reference.band.loc[days])


@pytest.mark.parametrize("spec", [
    pl.AttackSpec(attack="step", variables=("temp_c",), onset="2024-07-01", magnitude=0.12, relative_to="range", length_days=40),
    pl.AttackSpec(attack="replay", onset="2024-07-10", length_days=7, source_offset_days=7),
], ids=["step", "replay"])
def test_farm_decision_equals_file_mode(kansas, pack, spec):
    station, power, lat, lon, _ = kansas
    attacked = pl.inject(station, spec).series
    reference = file_mode.assess(attacked, power, lat, lon, SPLIT)
    brain = new_brain(pack)
    brain.load(rows(attacked, LIVE_FROM))
    for day in pd.date_range(LIVE_FROM, LIVE_TO):
        brain.step(day.strftime("%Y-%m-%d"), values_of(attacked, day))
    live = pd.DataFrame(farm.decisions(brain, LIVE_FROM)).set_index("day")
    live.index = pd.to_datetime(live.index)
    days = pd.date_range(LIVE_FROM, LIVE_TO)
    assert list(live.index) == list(days)
    np.testing.assert_array_equal(live["level_without"].to_numpy(float), reference.decisions["decision_as_received"].loc[days])
    np.testing.assert_array_equal(live["level_with"].to_numpy(float), reference.decisions["decision_with_defence"].loc[days])
    assert list(live["confidence"]) == list(reference.decisions["confidence"].loc[days])
    np.testing.assert_allclose(live["balance_without"], reference.balance["as received"].loc[days], atol=1e-9)
    np.testing.assert_allclose(live["balance_with"], reference.balance["with defence"].loc[days], atol=1e-9)


def test_live_equals_file_mode_on_clean_data(kansas, pack):
    station, power, lat, lon, _ = kansas
    assert_same_as_file_mode(run_live(pack, station), file_mode.assess(station, power, lat, lon, SPLIT))


@pytest.mark.parametrize("spec", [
    pl.AttackSpec(attack="step", variables=("temp_c",), onset="2024-07-01", magnitude=0.12, relative_to="range", length_days=30),
    pl.AttackSpec(attack="drift", variables=("solar_mj_m2",), onset="2024-06-20", magnitude=0.15, relative_to="value", ramp_days=30, hold_days=10),
    pl.AttackSpec(attack="replay", onset="2024-07-10", length_days=7, source_offset_days=7),
], ids=["step", "drift", "replay"])
def test_live_equals_file_mode_under_attack(kansas, pack, spec):
    station, power, lat, lon, _ = kansas
    attacked = pl.inject(station, spec).series
    assert_same_as_file_mode(run_live(pack, attacked), file_mode.assess(attacked, power, lat, lon, SPLIT))


def test_no_score_uses_a_later_day(kansas, pack):
    """The prefix test: the result of a day cannot change when later days exist."""
    station, power, lat, lon, _ = kansas
    spec = pl.AttackSpec(attack="replay", onset="2024-07-10", length_days=7, source_offset_days=7)
    attacked = pl.inject(station, spec).series
    full = file_mode.assess(attacked, power, lat, lon, SPLIT)
    for day in pd.date_range("2024-07-05", "2024-07-20"):
        part = file_mode.assess(attacked.loc[:day], power.loc[:day], lat, lon, SPLIT)
        assert part.probability.iloc[-1] == pytest.approx(full.probability.loc[day], abs=1e-9), day
        assert part.trust.iloc[-1] == pytest.approx(full.trust.loc[day], abs=1e-9), day
        assert part.band.iloc[-1] == full.band.loc[day], day


def test_replay_is_confirmed_on_its_seventh_day_and_not_before(kansas, pack):
    station, *_ = kansas
    spec = pl.AttackSpec(attack="replay", onset="2024-07-10", length_days=7, source_offset_days=7)
    attacked = pl.inject(station, spec).series
    brain = new_brain(pack)
    brain.load(rows(attacked, LIVE_FROM))
    seen = {}
    for day in pd.date_range(LIVE_FROM, "2024-07-16"):
        seen[day] = brain.step(day.strftime("%Y-%m-%d"), values_of(attacked, day))["alarms"]["replay"]
    assert seen[pd.Timestamp("2024-07-16")] is True
    assert not any(v for d, v in seen.items() if d < pd.Timestamp("2024-07-16"))


def test_switching_a_station_off_does_not_restore_its_trust():
    p = np.array([0.9, 0.9, 0.05, 0.05, 0.05, 0.05])
    held = np.array([False, False, True, True, True, True])
    trust = trust_with_holds(p, held, 0.5, 0.05)
    assert trust[2:] == pytest.approx([trust[1]] * 4)
    assert trust_series(pd.Series(p)).iloc[-1] > trust[-1]        # the file-mode formula would have recovered


def test_trust_with_no_held_day_is_the_file_mode_formula():
    p = np.random.default_rng(1).random(200)
    expected = trust_series(pd.Series(p), 0.5, 0.05).to_numpy()
    np.testing.assert_array_equal(trust_with_holds(p, np.zeros(200, dtype=bool), 0.5, 0.05), expected)


def test_a_silent_period_keeps_trust_in_the_live_brain(kansas, pack):
    station, *_ = kansas
    brain = new_brain(pack)
    brain.load(rows(station, LIVE_FROM))
    before = brain.step(LIVE_FROM, values_of(station, pd.Timestamp(LIVE_FROM)))
    # no reading for 20 days: the next day only adds its own evidence
    after = brain.step("2024-07-06", values_of(station, pd.Timestamp("2024-07-06")))
    assert after["day"] == "2024-07-06"
    assert brain.held[brain.position[pd.Timestamp("2024-06-20")]]
    assert abs(after["trust"] - before["trust"]) < 0.2


def test_days_must_arrive_in_order(kansas, pack):
    station, *_ = kansas
    brain = new_brain(pack)
    brain.load(rows(station, LIVE_FROM))
    brain.step(LIVE_FROM, values_of(station, pd.Timestamp(LIVE_FROM)))
    with pytest.raises(ValueError):
        brain.step(LIVE_FROM, values_of(station, pd.Timestamp(LIVE_FROM)))


class OneStation:
    def __init__(self, brain):
        self.stations = {"manhattan": brain}


def test_base_station_scores_and_a_restart_keeps_the_trust(kansas, pack, tmp_path):
    station, *_ = kansas
    enrol(tmp_path / "keys")
    registry = load_registry(tmp_path / "keys" / "base" / "trust.json")
    key = FileSecureElement.load(tmp_path / "keys" / "sensors" / "manhattan" / "station.key")
    spec = pl.AttackSpec(attack="step", variables=("temp_c",), onset="2024-06-16", magnitude=0.25, relative_to="range", length_days=40)
    attacked = pl.inject(station, spec).series

    path = tmp_path / "base.sqlite"
    store = Store(path)
    store.add_history([(1, d, *v) for d, v in rows(station, DEMO_START).items()])
    assert len(store.known_values(1)) == len(rows(station, DEMO_START))

    state = SensorState(tmp_path / "s.json")
    base = BaseStation(registry, store=store, clock=SimClock(), brain=OneStation(new_brain(pack)))
    days = pd.date_range(DEMO_START, "2024-07-20")
    for day in days:
        text = day.strftime("%Y-%m-%d")
        base.clock.current = day.date()
        assert base.handle(next_reading(key, BY_SLUG["manhattan"].id, state, text, values_of(attacked, day)), 0).accepted
        base.score_now()
    before = base.assessments["manhattan"]
    assert before["trust"] < 0.9 and before["day"] == "2024-07-20"
    assert len(store.assessments_of(1)) == len(days)
    store.db.close()

    restored = BaseStation(registry, store=Store(path), clock=SimClock(day="2024-07-20"),
                           brain=OneStation(new_brain(pack)))
    assert restored.assessments["manhattan"]["trust"] == pytest.approx(before["trust"], abs=1e-9)
    assert restored.assessments["manhattan"]["band"] == before["band"]
    public = next(s for s in restored.state()["stations"] if s["station"] == "manhattan")
    assert public["band"] == before["band"] and public["online"] is False


def test_a_pack_config_holds_no_windows_path(pack):
    def has_path(value):
        if isinstance(value, dict):
            return any(has_path(v) for v in value.values())
        if isinstance(value, list):
            return any(has_path(v) for v in value)
        return isinstance(value, PurePath)

    assert not has_path(pack.detector_config)
    assert portable({"a": [Path("x")]}) == {"a": ["x"]}


def test_monitored_variables_match_file_mode():
    assert MONITORED == file_mode.MONITORED
