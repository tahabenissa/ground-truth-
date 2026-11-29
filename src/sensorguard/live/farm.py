"""The farm decision of the live network, with and without SensorGuard.

It uses the product and the responses of file mode (product/water_balance.py, response/policy.py), so the decision shown
on stage is the one that was evaluated.  "Without" uses the readings as received.  "With" uses them after de-weighting
and quarantine.  tests/test_live_brain.py checks that the result equals file mode.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.detect import trust_score
from sensorguard.product import water_balance as wb
from sensorguard.response import policy

from .brain import VARIABLES, StationBrain

MARGIN_DAYS = 45    # enough earlier days for the 30-day balance and the 14-day "implicated" window


def _levels(brain: StationBrain) -> pd.DataFrame:
    """Dry and severe limits per month, from the station's clean training years."""
    cached = getattr(brain, "farm_levels", None)
    if cached is not None:
        return cached
    product = brain.pack.trust_config["product"]
    train_end = brain.day_index[pd.Timestamp(brain.pack.model.split["train_end"])] + 1
    frame = pd.DataFrame(brain.values[:train_end], index=brain.days[:train_end], columns=VARIABLES)
    balance = wb.water_balance(frame, brain.pack.latitude, product["window_days"], product["elevation_m"]).dropna()
    levels = wb.fit_levels(balance, product["dry_quantile"], product["severe_quantile"]).reindex(range(1, 13))
    levels["dry"] = levels["dry"].fillna(balance.quantile(product["dry_quantile"]))
    levels["severe"] = levels["severe"].fillna(balance.quantile(product["severe_quantile"]))
    brain.farm_levels = levels
    return levels


def _number(value: float) -> float | None:
    return None if not np.isfinite(value) else float(value)


def decisions(brain: StationBrain, since: str, through: str | None = None) -> list[dict]:
    """One row per day from ``since`` up to ``through`` (by default the last day given to the brain)."""
    current = pd.Timestamp(through) if through is not None else brain.current
    if current is None or current < brain.scoring_start:
        return []
    product, response = brain.pack.trust_config["product"], brain.pack.trust_config["response"]
    levels = _levels(brain)
    end = brain.day_index[current] + 1
    start = max(0, brain.first - MARGIN_DAYS)
    index = brain.days[start:end]
    scored = end - brain.first
    offset = brain.first - start

    trust = pd.Series(1.0, index=index)
    trust.iloc[offset:] = brain.trust_by_day[:scored]
    band = pd.Series(trust_score.TRUSTED, index=index, dtype=object)
    band.iloc[offset:] = brain.band_by_day[:scored]
    replay = pd.Series(False, index=index)
    with np.errstate(invalid="ignore"):
        replay.iloc[offset:] = brain.replay[:scored] < brain.params["replay"]["threshold"]

    station = pd.DataFrame(brain.values[start:end], index=index, columns=VARIABLES)
    residuals = pd.DataFrame(brain.residuals[start:end], index=index, columns=VARIABLES)
    weight = policy.weights(trust, band, brain.bands)
    implicated = policy.implicated(residuals, replay, response["implicated_days"], response["implicated_sd"])
    used = policy.apply(station, brain.reference.iloc[start:end], weight, implicated)

    window, elevation = int(product["window_days"]), product["elevation_m"]
    received = wb.water_balance(station, brain.pack.latitude, window, elevation)
    defended = wb.defended_balance(used, brain.reference.iloc[start:end], replay, int(brain.params["replay"]["block_days"]),
                                   brain.pack.latitude, window, elevation, response.get("replay_hindsight", False))
    level_received = wb.decision_levels(received, levels)
    level_defended = wb.decision_levels(defended, levels)
    confidence = (band == trust_score.TRUSTED).astype(float).rolling(window, min_periods=1).min()
    dry = levels["dry"].reindex(index.month).to_numpy()
    severe = levels["severe"].reindex(index.month).to_numpy()

    out = []
    for i in np.flatnonzero(index >= pd.Timestamp(since)):
        without, with_guard = level_received.iloc[i], level_defended.iloc[i]
        out.append({"day": index[i].strftime("%Y-%m-%d"),
                    "balance_without": _number(received.iloc[i]), "balance_with": _number(defended.iloc[i]),
                    "level_without": None if np.isnan(without) else int(without),
                    "level_with": None if np.isnan(with_guard) else int(with_guard),
                    "confidence": "TRUSTED" if confidence.iloc[i] >= 1 else "DEGRADED",
                    "dry": _number(dry[i]), "severe": _number(severe[i])})
    return out
