"""The neighbour witness: does a station still agree with the stations around it?

NASA POWER is a coarse grid, so a real extreme event can open a gap between a station and POWER.  Nearby stations feel
the same weather, so:

    all stations move together   ->  real weather
    one station moves alone      ->  suspicious

For one station and variable, on each day:

    gap       = station - median of the other stations
    residual  = (gap - usual gap of this month) / usual spread of this month

The usual gap and spread come from the clean training years only.  Everything here is causal.  A day with fewer than
``MINIMUM_VOTERS`` neighbours gives no neighbour evidence.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.cusum import CusumDetector

MONITORED = ["temp_c", "rh_pct", "wind_ms", "solar_mj_m2"]
FEATURES = ["n_cusum_ratio", "n_cusum_recent", "n_gap7", "n_gap30", "n_today"]
MINIMUM_VOTERS = 2
GAP_WINDOWS = {"n_gap7": (7, 5), "n_gap30": (30, 20)}
MIN_MONTH_DAYS = 20
SPREAD_FLOOR_SHARE = 0.05       # of the whole-period spread, so a very calm month cannot inflate its residuals


@dataclass
class NeighbourModel:
    offset: dict[str, np.ndarray]       # usual gap, per calendar month (index 0 = January)
    spread: dict[str, np.ndarray]
    cusum: dict[str, Any]
    cusum_config: dict[str, Any]
    gap_scale: dict[str, float]
    today_scale: float


def neighbour_median(others: list[pd.DataFrame], columns: list[str] | None = None,
                     minimum: int = MINIMUM_VOTERS) -> pd.DataFrame:
    """Median of the other stations, day by day.  Missing where fewer than ``minimum`` of them have a value."""
    columns = columns or MONITORED
    index = others[0].index
    stack = np.stack([o.reindex(index)[columns].to_numpy(dtype=float) for o in others])
    count = np.isfinite(stack).sum(axis=0)
    filled = np.where(np.isfinite(stack), stack, np.inf)        # avoids a warning on all-missing days
    ordered = np.sort(filled, axis=0)
    out = np.full(count.shape, np.nan)
    for size in range(minimum, len(others) + 1):
        mask = count == size
        out[mask] = 0.5 * (ordered[(size - 1) // 2][mask] + ordered[size // 2][mask])
    return pd.DataFrame(out, index=index, columns=columns)


def residuals(series: pd.DataFrame, median: pd.DataFrame, offset: dict[str, np.ndarray],
              spread: dict[str, np.ndarray]) -> pd.DataFrame:
    month = series.index.month.to_numpy() - 1
    return pd.DataFrame({v: (series[v].to_numpy(dtype=float) - median[v].to_numpy(dtype=float) - offset[v][month])
                         / spread[v][month] for v in MONITORED}, index=series.index)


def _rolling_gap(frame: pd.DataFrame, days: int, need: int) -> pd.Series:
    return frame.rolling(days, min_periods=need).mean().abs().max(axis=1)


def _frame(residual: pd.DataFrame) -> pd.DataFrame:
    return residual[MONITORED].add_prefix("reference_")


def fit(series: pd.DataFrame, median: pd.DataFrame, train_start: str, train_end: str,
        detector_config: dict[str, Any]) -> NeighbourModel:
    """Learn the usual gap to the neighbours on clean training days only."""
    train = series.loc[train_start:train_end]
    gap = (train[MONITORED] - median.loc[train.index, MONITORED]).astype(float)
    offset, spread = {}, {}
    for v in MONITORED:
        values = gap[v].dropna()
        whole_offset = float(values.median())
        whole_spread = max(1.4826 * float((values - whole_offset).abs().median()), 1e-6)
        offset[v], spread[v] = np.full(12, whole_offset), np.full(12, whole_spread)
        for month, part in values.groupby(values.index.month):
            if len(part) >= MIN_MONTH_DAYS:
                centre = float(part.median())
                offset[v][month - 1] = centre
                spread[v][month - 1] = max(1.4826 * float((part - centre).abs().median()),
                                           SPREAD_FLOOR_SHARE * whole_spread)
    train_residual = residuals(train, median.loc[train.index], offset, spread)

    cfg = copy.deepcopy(detector_config)
    cfg["monitored_variables"] = list(MONITORED)
    cfg["residual_variables"] = {v: f"reference_{v}" for v in MONITORED}
    cusum = CusumDetector().fit(_frame(train_residual), cfg)

    scales = {}
    for name, (days, need) in GAP_WINDOWS.items():
        history = _rolling_gap(train_residual, days, need).dropna()
        scales[name] = max(float(history.quantile(0.95)), 1e-6)
    today = train_residual.abs().max(axis=1).dropna()
    return NeighbourModel(offset, spread, cusum, cfg, scales, max(float(today.quantile(0.99)), 1e-6))


def features(model: NeighbourModel, residual: pd.DataFrame, index: pd.DatetimeIndex,
             persistence_days: int = 30) -> pd.DataFrame:
    """Daily neighbour evidence on ``index``.  ``residual`` also holds earlier days, for the rolling windows."""
    out = pd.DataFrame(index=index)
    scored = CusumDetector().score(_frame(residual.loc[index]), model.cusum, model.cusum_config)
    out["n_cusum_ratio"] = (scored["score"] / model.cusum["threshold"]).clip(0, 3)
    out["n_cusum_recent"] = scored["flag"].rolling(persistence_days, min_periods=1).sum()
    for name, (days, need) in GAP_WINDOWS.items():
        out[name] = (_rolling_gap(residual, days, need) / model.gap_scale[name]).reindex(index).clip(0, 5)
    out["n_today"] = (residual.abs().max(axis=1) / model.today_scale).reindex(index).clip(0, 5)
    return out.fillna(0.0)[FEATURES]
