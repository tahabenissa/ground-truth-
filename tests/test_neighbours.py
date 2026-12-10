"""The neighbour witness: its median, its residuals, and that it never uses a later day."""

from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from sensorguard.detect import fusion
from sensorguard.detect import neighbours as nb
from sensorguard.detect import rain_check as rc
from sensorguard.detect import two_witness as tw
from sensorguard.detect.trust_score import DEWEIGHTED, QUARANTINED, TRUSTED, Bands, trust_series
from sensorguard.live.brain import VARIABLES
from sensorguard.live.contract import STATIONS
from sensorguard.live.neighbour_watch import NeighbourWatch
from sensorguard.processing.detector_s.base import load_detector_config

DAYS = pd.date_range("2021-01-01", "2024-12-31", freq="D", name="date")


def station(seed: int, shift: float = 0.0) -> pd.DataFrame:
    """A shared weather signal plus a little noise of this station's own."""
    weather = np.random.default_rng(100).normal(0, 3, len(DAYS)).cumsum() * 0.02 + 15 * np.sin(2 * np.pi * DAYS.dayofyear / 365)
    rng = np.random.default_rng(seed)
    return pd.DataFrame({v: weather + 40 + shift + rng.normal(0, 0.4, len(DAYS)) for v in nb.MONITORED}, index=DAYS)


@pytest.fixture(scope="module")
def group():
    return [station(i, shift=i * 0.2) for i in range(1, 6)]


@pytest.fixture(scope="module")
def fitted(group):
    median = nb.neighbour_median(group[1:])
    return nb.fit(group[0], median, "2021-01-01", "2023-12-31", load_detector_config()), median


def test_median_is_exact_and_robust_to_one_liar():
    days = pd.date_range("2024-01-01", periods=1)
    frames = [pd.DataFrame({v: [value] for v in nb.MONITORED}, index=days) for value in (10.0, 11.0, 12.0, 500.0)]
    assert nb.neighbour_median(frames).iloc[0, 0] == pytest.approx(11.5)


def test_median_ignores_missing_values_and_needs_two_voters():
    days = pd.date_range("2024-01-01", periods=1)
    frame = lambda value: pd.DataFrame({v: [value] for v in nb.MONITORED}, index=days)
    assert nb.neighbour_median([frame(10.0), frame(np.nan), frame(14.0)]).iloc[0, 0] == pytest.approx(12.0)
    assert np.isnan(nb.neighbour_median([frame(10.0), frame(np.nan), frame(np.nan)]).iloc[0, 0])


def test_shared_weather_gives_no_neighbour_evidence(group, fitted):
    model, median = fitted
    cold = [s.copy() for s in group]
    for s in cold:
        s.loc["2024-01-10":"2024-01-20"] -= 20.0
    res = nb.residuals(cold[0], nb.neighbour_median(cold[1:]), model.offset, model.spread)
    x = nb.features(model, res, DAYS[DAYS >= "2024-01-01"])
    assert x.loc["2024-01-10":"2024-01-25", "n_cusum_recent"].max() == 0
    assert x.loc["2024-01-10":"2024-01-25", "n_gap7"].max() < 1.5


def test_a_station_moving_alone_is_visible(group, fitted):
    model, median = fitted
    attacked = group[0].copy()
    attacked.loc["2024-06-01":"2024-07-30", "temp_c"] += 2.0
    res = nb.residuals(attacked, median, model.offset, model.spread)
    x = nb.features(model, res, DAYS[DAYS >= "2024-01-01"])
    assert x.loc["2024-06-01":"2024-06-15", "n_cusum_recent"].max() >= 1
    assert x.loc["2024-06-20", "n_gap7"] > 2


def test_no_feature_uses_a_later_day(group, fitted):
    model, median = fitted
    attacked = group[0].copy()
    attacked.loc["2024-06-01":, "temp_c"] += 2.0
    res = nb.residuals(attacked, median, model.offset, model.spread)
    index = DAYS[DAYS >= "2024-01-01"]
    full = nb.features(model, res, index)
    for day in pd.date_range("2024-05-28", "2024-06-12"):
        part = nb.features(model, res.loc[:day], index[index <= day])
        pd.testing.assert_series_equal(part.iloc[-1], full.loc[day], check_names=False, check_dtype=False)


BANDS = Bands(deweight=0.6, quarantine=0.3)


@pytest.mark.parametrize("power, neighbour, expected", [
    (TRUSTED, TRUSTED, TRUSTED),
    (TRUSTED, DEWEIGHTED, TRUSTED),          # a mild neighbour signal alone raises nothing
    (TRUSTED, QUARANTINED, DEWEIGHTED),      # the neighbours alone cannot quarantine
    (DEWEIGHTED, TRUSTED, DEWEIGHTED),
    (DEWEIGHTED, DEWEIGHTED, DEWEIGHTED),
    (DEWEIGHTED, QUARANTINED, QUARANTINED),  # both witnesses object
    (QUARANTINED, TRUSTED, QUARANTINED),     # a weak neighbour signal (wind) cannot clear a NASA POWER alarm
])
def test_final_band(power, neighbour, expected):
    assert tw.final_band(power, neighbour) == expected


def test_the_earlier_limit_can_still_be_measured():
    assert tw.final_band(TRUSTED, DEWEIGHTED, alone_orange_at=DEWEIGHTED) == DEWEIGHTED


def test_shared_weather_needs_three_neighbours():
    days = pd.date_range("2024-01-01", periods=3)
    trust = pd.DataFrame({"a": [0.5, 0.5, 0.9], "b": [0.5, 0.5, 0.9], "c": [0.5, 0.9, 0.9], "d": [0.9, 0.9, 0.9]}, index=days)
    assert tw.shared_weather(trust, BANDS).tolist() == [True, False, False]


def test_a_shared_weather_day_cannot_lower_trust():
    days = pd.date_range("2024-01-01", periods=4)
    p = pd.Series([0.9, 0.9, 0.9, 0.9], index=days)
    no_event = tw.trust_with_shared_weather(p, pd.Series(False, index=days), 0.5, 0.05)
    event = tw.trust_with_shared_weather(p, pd.Series([False, True, True, True], index=days), 0.5, 0.05)
    assert event.iloc[1:].tolist() == [event.iloc[0]] * 3
    assert no_event.iloc[-1] < event.iloc[-1]


def test_trust_can_still_recover_on_a_shared_weather_day():
    days = pd.date_range("2024-01-01", periods=3)
    p = pd.Series([0.9, 0.05, 0.05], index=days)
    trust = tw.trust_with_shared_weather(p, pd.Series([False, True, True], index=days), 0.5, 0.05)
    assert trust.iloc[2] > trust.iloc[1] > trust.iloc[0]


def test_without_shared_weather_it_is_the_normal_trust_formula():
    days = pd.date_range("2024-01-01", periods=200)
    p = pd.Series(np.random.default_rng(3).random(200), index=days)
    expected = trust_series(p, 0.5, 0.05)
    pd.testing.assert_series_equal(tw.trust_with_shared_weather(p, pd.Series(False, index=days), 0.5, 0.05), expected)


def rain(*values):
    return pd.Series(values, index=pd.date_range("2024-06-01", periods=len(values)), dtype=float)


def test_a_strike_needs_both_neighbours_wet_and_this_gauge_dry():
    own = rain(0.0, 0.0, 6.0, 0.0, np.nan)
    first = rain(8.0, 8.0, 8.0, 3.0, 8.0)
    second = rain(9.0, 2.0, 9.0, 9.0, 9.0)
    assert rc.strikes(own, [first, second]).tolist() == [True, False, False, False, False]


def test_a_missing_neighbour_is_never_a_strike():
    assert not rc.strikes(rain(0.0), [rain(9.0), rain(np.nan)]).any()


def test_one_strike_is_not_an_alarm_but_two_in_the_window_are():
    days = pd.date_range("2024-06-01", periods=45)
    strike = pd.Series(False, index=days)
    strike.iloc[2] = True
    assert not rc.alarms(strike).any()
    strike.iloc[20] = True
    alarm = rc.alarms(strike)
    assert not alarm.iloc[:20].any() and alarm.iloc[20]


def test_two_strikes_too_far_apart_are_not_an_alarm():
    days = pd.date_range("2024-06-01", periods=60)
    strike = pd.Series(False, index=days)
    strike.iloc[[2, 40]] = True
    assert not rc.alarms(strike).any()


def test_file_mode_never_loads_the_neighbour_code():
    """The jury's file may have no neighbours: file mode must stay exactly what Gate 2 measured."""
    code = "import sys, sensorguard.assess; print([m for m in sys.modules if m.endswith(('.neighbours', '.two_witness', '.rain_check'))])"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip() == "[]"


@pytest.fixture(scope="module")
def watch_setup(group):
    slugs = [s.slug for s in STATIONS]
    frames = dict(zip(slugs, group))
    cfg = load_detector_config()
    models = {s: nb.fit(f, nb.neighbour_median([o for n, o in frames.items() if n != s]), "2021-01-01", "2023-12-31", cfg)
              for s, f in frames.items()}
    rng = np.random.default_rng(5)
    x = pd.DataFrame(rng.random((400, len(nb.FEATURES))) * 3, columns=nb.FEATURES)
    model = fusion.fit(x, x["n_gap7"] > 1.8, feature_names=list(nb.FEATURES))
    saved = {"models": models, "fusion": model, "bands": Bands(deweight=0.6, quarantine=0.33),
             "trust": {"fall_rate": 0.5, "recovery_rate": 0.05}, "persistence_days": 30}
    return slugs, frames, saved


def full_values(frame, day):
    row = frame.loc[day]
    return [float(row[v]) if v in row.index else 0.0 for v in VARIABLES]


def new_watch(saved, frames, through="2023-12-31"):
    watch = NeighbourWatch(saved)
    rows = {s: {d.strftime("%Y-%m-%d"): full_values(f, d) for d in f.loc[:through].index} for s, f in frames.items()}
    watch.load(rows, {}, through)
    return watch


def test_live_neighbour_check_equals_the_batch_formulas(watch_setup):
    slugs, frames, saved = watch_setup
    attacked = {**frames, slugs[2]: frames[slugs[2]].copy()}
    attacked[slugs[2]].loc["2024-02-01":"2024-03-15", "temp_c"] += 2.5
    watch = new_watch(saved, attacked)
    days = pd.date_range("2024-01-01", "2024-03-31")
    live = {}
    for day in days:
        text = day.strftime("%Y-%m-%d")
        for s in slugs:
            watch.add_reading(s, text, full_values(attacked[s], day))
        live[day] = next(r for r in watch.evaluate(text) if r["station"] == slugs[2])
    series = attacked[slugs[2]]
    median = nb.neighbour_median([attacked[s] for s in slugs if s != slugs[2]])
    model = saved["models"][slugs[2]]
    res = nb.residuals(series, median, model.offset, model.spread)
    x = nb.features(model, res, days, 30)
    expected = trust_series(saved["fusion"].probability(x), 0.5, 0.05)
    np.testing.assert_allclose([live[d]["trust"] for d in days], expected.to_numpy(), atol=1e-9)


def test_a_quarantined_neighbour_cannot_vote(watch_setup):
    slugs, frames, saved = watch_setup
    watch = new_watch(saved, frames)
    for s in slugs:
        watch.add_reading(s, "2024-01-01", full_values(frames[s], pd.Timestamp("2024-01-01")))
    assert len(watch._voters(slugs[0], watch.index["2024-01-01"])) == 4
    watch.note_band(slugs[1], "2023-12-31", QUARANTINED)
    assert slugs[1] not in watch._voters(slugs[0], watch.index["2024-01-01"])


def test_too_few_neighbours_gives_no_verdict(watch_setup):
    slugs, frames, saved = watch_setup
    watch = new_watch(saved, frames)
    day = pd.Timestamp("2024-01-01")
    for s in slugs[:2]:
        watch.add_reading(s, "2024-01-01", full_values(frames[s], day))
    result = next(r for r in watch.evaluate("2024-01-01") if r["station"] == slugs[0])
    assert result["voters"] == 1 and result["status"] == "unavailable"
    assert result["voted"] == [slugs[1]]          # the dashboard card names who voted


def test_a_restart_continues_exactly_even_after_a_late_reading(watch_setup):
    slugs, frames, saved = watch_setup
    attacked = {**frames, slugs[0]: frames[slugs[0]].copy()}
    attacked[slugs[0]].loc["2024-01-10":, "temp_c"] += 3.0
    first = new_watch(saved, attacked)
    days = pd.date_range("2024-01-01", "2024-02-10")
    for day in days[:25]:
        text = day.strftime("%Y-%m-%d")
        for s in slugs:
            if not (s == slugs[3] and text == "2024-01-20"):        # this reading arrives after the day was judged
                first.add_reading(s, text, full_values(attacked[s], day))
        first.evaluate(text)
    first.add_reading(slugs[3], "2024-01-20", full_values(attacked[slugs[3]], pd.Timestamp("2024-01-20")))

    second = new_watch(saved, attacked)
    for s in slugs:
        for day in days[:25]:
            second.add_reading(s, day.strftime("%Y-%m-%d"), full_values(attacked[s], day))
    second.restore(json.loads(json.dumps(first.snapshot())))
    for day in days[25:]:
        text = day.strftime("%Y-%m-%d")
        for s in slugs:
            first.add_reading(s, text, full_values(attacked[s], day))
            second.add_reading(s, text, full_values(attacked[s], day))
        a, b = first.evaluate(text), second.evaluate(text)
        for x, y in zip(a, b):
            assert x["status"] == y["status"]
            assert x["trust"] == pytest.approx(y["trust"], abs=1e-12)


def test_a_covered_gauge_raises_the_live_rain_alarm(watch_setup):
    slugs, frames, saved = watch_setup
    watch = new_watch(saved, frames)
    alarms = []
    for k, day in enumerate(pd.date_range("2024-01-01", periods=12)):
        text = day.strftime("%Y-%m-%d")
        for s in slugs:
            values = full_values(frames[s], day)
            values[VARIABLES.index("precip_mm")] = 0.0 if s == "manhattan" else (9.0 if k in (3, 8) else 0.0)
            watch.add_reading(s, text, values)
        alarms.append(next(r for r in watch.evaluate(text) if r["station"] == "manhattan")["rain_alarm"])
    assert not any(alarms[:8]) and alarms[8]


def test_fit_uses_only_the_training_years(group):
    median = nb.neighbour_median(group[1:])
    changed = group[0].copy()
    changed.loc["2024-01-01":] += 50.0
    cfg = load_detector_config()
    a, b = nb.fit(group[0], median, "2021-01-01", "2023-12-31", cfg), nb.fit(changed, median, "2021-01-01", "2023-12-31", cfg)
    for v in nb.MONITORED:
        np.testing.assert_array_equal(a.offset[v], b.offset[v])
        np.testing.assert_array_equal(a.spread[v], b.spread[v])
    assert a.gap_scale == b.gap_scale
