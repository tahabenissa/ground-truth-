"""Detector S on a pipeline run: fit every statistical test on the train years, score the rest.

The detectors themselves live in ``sensorguard.processing.detector_s``; this
module only feeds them.  It takes the two things a run produces,

    reference   standardised reference residuals, one column per variable
    received    the station values that got through layer 1

puts them in the column layout of ``config/detector_s.yaml`` (``reference_<var>``
for residuals, ``station_<var>`` for station values), fits each detector on the
train period only and scores the scoring period (the validation year by
default).

The combined flag is a plain OR of the detector flags.  Fusing them into a
compromise probability is the job of the trust score, not of detector S.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config
from sensorguard.processing.detector_s.change_point import ChangePointDetector
from sensorguard.processing.detector_s.cusum import CusumDetector
from sensorguard.processing.detector_s.mahalanobis import MahalanobisDetector
from sensorguard.processing.detector_s.replay import ReplayDetector
from sensorguard.processing.detector_s.trend import TrendDetector

DETECTORS = (CusumDetector, ChangePointDetector, TrendDetector, ReplayDetector, MahalanobisDetector)


@dataclass
class DetectorSResult:
    daily: pd.DataFrame                  # scoring period: <name>_score, <name>_flag, flag (OR of all)
    episodes: list[dict]                 # change-point episodes with estimated onset
    params: dict[str, Any]               # fitted parameters per detector (thresholds etc.)
    seconds: dict[str, float] = field(default_factory=dict)

    @property
    def names(self) -> list[str]:
        return [c[: -len("_flag")] for c in self.daily.columns if c.endswith("_flag")]


def detector_frame(reference: pd.DataFrame, received: pd.DataFrame) -> pd.DataFrame:
    """One table in the detector S column layout."""
    frame = pd.concat([reference.add_prefix("reference_"), received.add_prefix("station_")], axis=1)
    frame.index.name = "date"
    return frame.sort_index()


def run(reference: pd.DataFrame, received: pd.DataFrame, split: dict[str, str],
        cfg: dict[str, Any] | None = None, detectors=DETECTORS) -> DetectorSResult:
    """Fit on [train_start, train_end], score [validation_start, validation_end]."""
    cfg = cfg or load_detector_config()
    frame = detector_frame(reference, received)
    train = frame.loc[split["train_start"] : split["train_end"]]
    test = frame.loc[split["validation_start"] : split["validation_end"]]
    columns: dict[str, pd.Series] = {}
    params: dict[str, Any] = {}
    seconds: dict[str, float] = {}
    episodes: list[dict] = []
    for cls in detectors:
        det = cls()
        t = time.perf_counter()
        p = det.fit(train, cfg)
        out = det.score(test, p, cfg)
        if isinstance(det, ChangePointDetector):
            episodes = det.episodes(test, p, cfg)
        seconds[det.name] = time.perf_counter() - t
        columns[f"{det.name}_score"] = out["score"].astype(float)
        columns[f"{det.name}_flag"] = out["flag"].astype(int)
        params[det.name] = {k: v for k, v in p.items() if k not in ("history", "train_history", "train_blocks")}
    daily = pd.DataFrame(columns, index=test.index)
    daily["flag"] = daily[[c for c in daily.columns if c.endswith("_flag")]].max(axis=1).astype(int)
    return DetectorSResult(daily, episodes, params, seconds)


def evaluate(daily: pd.DataFrame, attacked: pd.Series) -> pd.DataFrame:
    """Per detector: share of attacked days flagged, delay to first flag, clean-day alarm rate.

    ``attacked`` is the per-day label (True on attacked days that reached the
    pipeline).  Days with no score count as not flagged.
    """
    attacked = attacked.reindex(daily.index).fillna(False).astype(bool)
    att_days = daily.index[attacked]
    rows = []
    for name in [c[: -len("_flag")] for c in daily.columns if c.endswith("_flag")] + ["flag"]:
        col = name if name == "flag" else f"{name}_flag"
        flags = daily[col].astype(bool)
        hits = flags[attacked]
        first = hits[hits].index.min() if hits.any() else pd.NaT
        rows.append({
            "detector": "any" if name == "flag" else name,
            "detected": bool(hits.any()),
            "flagged_in_attack": float(hits.mean()) if len(att_days) else np.nan,
            "days_to_first_flag": float((first - att_days[0]).days) if pd.notna(first) else np.nan,
            "false_alarm_rate": float(flags[~attacked].mean()) if (~attacked).any() else np.nan,
        })
    return pd.DataFrame(rows).set_index("detector")
