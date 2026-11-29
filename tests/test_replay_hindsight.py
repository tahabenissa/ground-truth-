"""Phase 2: a confirmed replay is corrected in hindsight, and never before it was confirmed."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sensorguard.product import water_balance as wb
from sensorguard.response import policy

LAT = 39.2
DAYS = pd.date_range("2024-06-01", periods=80, freq="D")


@pytest.fixture
def weather() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    return pd.DataFrame({"temp_c": 25 + rng.normal(0, 3, len(DAYS)), "rh_pct": 60 + rng.normal(0, 8, len(DAYS)),
                         "wind_ms": 2 + rng.random(len(DAYS)), "precip_mm": rng.exponential(2, len(DAYS)),
                         "solar_mj_m2": 22 + rng.normal(0, 3, len(DAYS))}, index=DAYS)


def test_a_replay_alarm_marks_its_block_from_the_day_it_was_confirmed():
    flags = pd.Series(False, index=DAYS)
    flags.loc["2024-06-20"] = flags.loc["2024-06-21"] = True
    known = policy.copied_since(flags, block_days=7)
    assert known.loc["2024-06-13"] is pd.NaT
    assert (known.loc["2024-06-14":"2024-06-20"] == pd.Timestamp("2024-06-20")).all()   # first confirmation kept
    assert known.loc["2024-06-21"] == pd.Timestamp("2024-06-21")
    assert known.loc["2024-06-22":].isna().all()


def test_without_any_replay_it_is_the_normal_balance(weather):
    none = pd.Series(pd.NaT, index=DAYS, dtype="datetime64[ns]")
    got = wb.water_balance_hindsight(weather, weather * 2, none, LAT)
    pd.testing.assert_series_equal(got, wb.water_balance(weather, LAT), check_names=False)


def test_a_correction_is_never_used_before_it_is_known(weather):
    flags = pd.Series(False, index=DAYS)
    flags.loc["2024-07-01"] = True
    known = policy.copied_since(flags, block_days=7)
    fixed = weather.copy()
    fixed.loc["2024-06-25":"2024-07-01", "precip_mm"] += 40.0
    got = wb.water_balance_hindsight(weather, fixed, known, LAT)
    plain = wb.water_balance(weather, LAT)
    pd.testing.assert_series_equal(got.loc[:"2024-06-30"], plain.loc[:"2024-06-30"], check_names=False)
    assert got.loc["2024-07-01"] == pytest.approx(plain.loc["2024-07-01"] + 7 * 40.0)
    # Once the corrected days leave the 30-day window, the two balances agree again.
    assert got.loc["2024-07-30"] == pytest.approx(plain.loc["2024-07-30"] + 1 * 40.0)      # 1 July is the last one in
    pd.testing.assert_series_equal(got.loc["2024-07-31":], plain.loc["2024-07-31":], check_names=False)


def test_a_missing_day_keeps_the_balance_unknown(weather):
    gap = weather.copy()
    gap.loc["2024-06-10", "temp_c"] = np.nan
    none = pd.Series(pd.NaT, index=DAYS, dtype="datetime64[ns]")
    got = wb.water_balance_hindsight(gap, gap, none, LAT)
    assert got.loc["2024-06-10":"2024-07-09"].isna().all() and got.loc["2024-07-10"] == got.loc["2024-07-10"]


def test_the_estimate_keeps_received_values_where_the_reference_is_missing(weather):
    reference = weather + 1.0
    reference.loc["2024-06-05", "temp_c"] = np.nan
    estimate = policy.replay_estimate(weather, reference)
    assert estimate.loc["2024-06-05", "temp_c"] == weather.loc["2024-06-05", "temp_c"]
    assert estimate.loc["2024-06-06", "precip_mm"] == weather.loc["2024-06-06", "precip_mm"] + 1.0
