"""The live brain: one fitted model pack per station, scored one new day at a time.

Each day gets the same detectors, fusion, trust and bands as file mode (assess.py), but only the newest day is
computed: every score is causal, so a past day can never change.  tests/test_live_brain.py checks that the result
equals file mode.

One deliberate difference: a day with no reading at all leaves trust unchanged.  File mode counts such a day as
"no evidence", which slowly restores trust, so an attacker could clean a station just by switching it off.
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any

import joblib
import numpy as np
import pandas as pd

from sensorguard.detect import fusion, statistical, trust_score
from sensorguard.processing.calibrate import season_labels, witness
from sensorguard.processing.detector_s import stats
from sensorguard.processing.residuals.reference import apply_reference_residuals
from sensorguard.response import policy
from sensorguard.response.policy import REASONS

from . import contract
from .contract import STATIONS
from .neighbour_watch import NeighbourWatch

VARIABLES = list(contract.VARIABLES)    # pandas reads a list as columns, and a tuple as one label
MONITORED = ["temp_c", "rh_pct", "wind_ms", "solar_mj_m2"]
MANIFEST = "manifest.json"
FUSION_FILE = "fusion.joblib"
NEIGHBOURS_FILE = "neighbours.joblib"
RAIN = VARIABLES.index("precip_mm")
GAP_WINDOWS = {"gap7": (7, 5), "gap30": (30, 20)}       # days, minimum days (detect/fusion.py)


@dataclass
class ModelPack:
    """Everything fitted on one station's clean training years."""

    slug: str
    latitude: float
    longitude: float
    power: pd.DataFrame                 # the NASA POWER witness for this station
    calibration: dict[str, Any]
    prep_config: dict[str, Any]
    detector_config: dict[str, Any]
    model: statistical.FittedDetectorS
    trust_config: dict[str, Any]


def portable(value: Any) -> Any:
    """Paths become text, so a pack built on Windows loads in the Linux container."""
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, dict):
        return {key: portable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [portable(item) for item in value]
    return value


def detector_config(base: dict[str, Any]) -> dict[str, Any]:
    """The detector settings of file mode for a station with all five variables."""
    cfg = portable(copy.deepcopy(base))
    cfg["monitored_variables"] = list(MONITORED)
    cfg["variables"] = list(VARIABLES)
    cfg["residual_variables"] = {v: f"reference_{v}" for v in VARIABLES}
    cfg["replay"] = {**cfg["replay"], "columns": {v: f"station_{v}" for v in MONITORED}}
    cfg["change_point"] = {**cfg["change_point"], "test_variables": list(MONITORED)}
    return cfg


def trust_with_holds(p: np.ndarray, held: np.ndarray, fall_rate: float, recovery_rate: float) -> np.ndarray:
    """trust_score.trust_series, except that a held day (no reading) changes nothing."""
    risk = 0.0
    out = np.empty(len(p))
    for i, (pt, hold) in enumerate(zip(np.nan_to_num(p, nan=0.0), held)):
        if not hold:
            a = fall_rate if pt > risk else recovery_rate
            risk += a * (pt - risk)
        out[i] = 1.0 - risk
    return out


class StationBrain:
    def __init__(self, pack: ModelPack, fusion_model: fusion.FusionModel, bands: trust_score.Bands):
        self.pack, self.fusion, self.bands = pack, fusion_model, bands
        split = pack.model.split
        self.scoring_start = pd.Timestamp(split["validation_start"])
        self.days = pd.date_range(split["train_start"], split["validation_end"], freq="D", name="date")
        self.day_index = {day: t for t, day in enumerate(self.days)}
        self.first = self.day_index[self.scoring_start]
        self.scoring_days = self.days[self.first:]
        self.position = {day: i for i, day in enumerate(self.scoring_days)}
        self.power = pack.power.reindex(self.days)[VARIABLES]
        total, scored = len(self.days), len(self.scoring_days)
        self.values = np.full((total, len(VARIABLES)), np.nan)
        self.residuals = np.full((total, len(VARIABLES)), np.nan)
        self.detectors = {det.name: (det, params) for det, params in pack.model.fitted}
        self.params = {name: params for name, (_, params) in self.detectors.items()}
        self._prepare_residuals()

        self.trend = np.full(scored, np.nan)
        self.replay = np.full(scored, np.nan)
        self.held = np.ones(scored, dtype=bool)
        self.trust_by_day = np.full(scored, np.nan)                         # kept for the farm decision
        self.band_by_day = np.full(scored, trust_score.TRUSTED, dtype=object)
        self.cusum_flags = np.zeros(scored, dtype=int)
        self.current: pd.Timestamp | None = None

        cusum = self.params["cusum"]
        self.cusum_columns = [VARIABLES.index(v) for v in cusum["variables"]]
        self.cusum_up = np.zeros(len(self.cusum_columns))
        self.cusum_down = np.zeros(len(self.cusum_columns))
        self.maha_columns = [VARIABLES.index(c[len("reference_"):]) for c in self.params["mahalanobis"]["columns"]]
        self.trend_columns = [VARIABLES.index(v) for v in self.params["trend"]["variables"]]
        self.replay_columns = [VARIABLES.index(c[len("station_"):]) for c in self.params["replay"]["columns"]]
        self.gap_columns = [j for j, v in enumerate(VARIABLES) if v not in fusion.GAP_EXCLUDED]
        self.gap_scale: dict[str, float] | None = None
        self.risk = 0.0
        self.band = trust_score.TRUSTED
        tc = pack.trust_config
        self.persistence = int(tc["fusion"]["persistence_days"])
        self.fall_rate, self.recovery_rate = tc["trust"]["fall_rate"], tc["trust"]["recovery_rate"]
        combined = pack.model.cfg.get("combined_flag_detectors") or list(self.detectors)
        self.combined = set(combined)

    def _prepare_residuals(self) -> None:
        """What is known before any reading arrives: the witness and the seasonal calibration of every day."""
        cfg, calibration = self.pack.prep_config, self.pack.calibration
        self.witness = witness(self.power, calibration)[VARIABLES].to_numpy(dtype=float)
        self.reference = policy.calibrated_reference(self.power, calibration, cfg).reindex(columns=VARIABLES)
        labels = season_labels(self.days, cfg["season_definition"]).to_numpy()
        self.offset = np.full(self.values.shape, np.nan)
        self.spread = np.full(self.values.shape, np.nan)
        for j, variable in enumerate(VARIABLES):
            for season in cfg["season_definition"]:
                fitted = calibration["variables"][variable]["seasons"][season]
                if fitted["offset"] is not None and fitted["spread"] > 0:
                    mask = labels == season
                    self.offset[mask, j], self.spread[mask, j] = fitted["offset"], fitted["spread"]
        self.is_log = np.array([cfg["variables"][v]["transform"] == "log_ratio" for v in VARIABLES])
        self.pseudocount = cfg["log_ratio_pseudocount"]
        self.rain_threshold = cfg["rainy_day_threshold_mm"]

    def _residual(self, t: int) -> np.ndarray:
        """The same formula as apply_reference_residuals, for one day."""
        s, w = self.values[t], self.witness[t]
        with np.errstate(invalid="ignore", divide="ignore"):
            log_gap = np.log((s + self.pseudocount) / (w + self.pseudocount))
        gap = np.where(self.is_log, log_gap, s - w)
        out = (gap - self.offset[t]) / self.spread[t]
        if s[RAIN] <= self.rain_threshold and w[RAIN] <= self.rain_threshold:
            out[RAIN] = np.nan
        return out

    # ---------------------------------------------------------------- loading the past

    def load(self, rows: dict[str, list[float | None]]) -> dict | None:
        """Load every reading known so far (warm start, or after a restart) and score up to the last one."""
        if not rows:
            return None
        for day, values in rows.items():
            self.values[self.day_index[pd.Timestamp(day)]] = [np.nan if v is None else v for v in values]
        last = pd.Timestamp(max(rows))
        end = self.day_index[last] + 1
        station = pd.DataFrame(self.values[:end], index=self.days[:end], columns=VARIABLES)
        computed = apply_reference_residuals(station, self.power.iloc[:end], self.pack.calibration, self.pack.prep_config)
        self.residuals[:end] = computed.reindex(self.days[:end])[VARIABLES].to_numpy(dtype=float)
        self.current = last
        if last < self.scoring_start:
            return None

        residuals = pd.DataFrame(self.residuals[:end], index=self.days[:end], columns=VARIABLES)
        test = statistical.detector_frame(residuals, station).loc[self.scoring_start:last]
        for name, target in (("trend", self.trend), ("replay", self.replay)):
            det, params = self.detectors[name]
            target[: len(test)] = det.score(test, params, self.pack.model.cfg)["score"].to_numpy(dtype=float)
        result = None
        for i in range(len(test)):
            self.held[i] = bool(np.isnan(self.values[self.first + i]).all())
            result = self._score_day(i)
        return result

    # ---------------------------------------------------------------- one new day

    def step(self, day: str, values: list[float | None]) -> dict:
        """Score a new day.  Days skipped since the last reading stay missing and leave trust unchanged."""
        started = time.perf_counter()
        target = pd.Timestamp(day)
        if self.current is not None and target <= self.current:
            raise ValueError(f"{self.pack.slug}: day {day} is not after {self.current.date()}")
        first = self.scoring_start if self.current is None else self.current + pd.Timedelta(days=1)
        for skipped in pd.date_range(first, target - pd.Timedelta(days=1), freq="D"):
            self._add_day(skipped, None)
        result = self._add_day(target, values)
        result["seconds"] = time.perf_counter() - started
        return result

    def _add_day(self, day: pd.Timestamp, values: list[float | None] | None) -> dict:
        t = self.day_index[day]
        if values is not None:
            self.values[t] = [np.nan if v is None else v for v in values]
            self.residuals[t] = self._residual(t)
        self.current = day
        i = self.position[day]
        self.held[i] = bool(np.isnan(self.values[t]).all())
        self.trend[i] = self._trend_today(t)
        self.replay[i] = self._replay_today(t)
        return self._score_day(i)

    def _trend_today(self, t: int) -> float:
        det, p = self.detectors["trend"]
        if not np.isfinite(self.residuals[t, self.trend_columns]).all():
            return np.nan
        best = -np.inf
        for v, j in zip(p["variables"], self.trend_columns):
            past = np.asarray(p.get("train_history", {}).get(v, []), dtype=float)
            x = np.concatenate([past, self.residuals[self.first : t + 1, j]])[-(p["window_days"] + 1):]
            w = det._prewhiten(pd.Series(x), p, v)
            y = w[max(0, w.size - p["window_days"]):]
            if y.size < p["min_train_days"] or np.isnan(y).mean() > p["max_missing"]:
                return np.nan
            best = max(best, abs(stats.mann_kendall(y)[2]))
        return float(best)

    def _replay_today(self, t: int) -> float:
        p = self.params["replay"]
        block, scale = p["block_days"], np.asarray(p["scale"], dtype=float)
        recent = self.values[self.first : t + 1][:, self.replay_columns] / scale
        if not np.isfinite(recent[-1]).all():
            return np.nan
        values = np.vstack([np.asarray(p["history"], dtype=float), recent])
        n = values.shape[0]
        lags = min(p["max_lag"], n - block)
        if lags < 1:
            return np.nan
        windows = np.lib.stride_tricks.sliding_window_view(values[:-1], block, axis=0)   # (windows, variables, block)
        earlier = windows[n - block - np.arange(1, lags + 1)].transpose(0, 2, 1)
        distance = np.abs(values[n - block:] - earlier).mean(axis=2).mean(axis=1)        # NaN if any value is missing
        finite = distance[np.isfinite(distance)]
        return float(finite.min()) if finite.size else np.nan

    # ---------------------------------------------------------------- detectors, fusion, trust, band

    def _cusum_today(self, i: int, t: int) -> tuple[float, bool]:
        """One step of stats.whiten + stats.cusum_restart, with the sums kept between days."""
        p = self.params["cusum"]
        today = self.residuals[t, self.cusum_columns]
        white = np.full(today.size, np.nan)
        for k, (v, j) in enumerate(zip(p["variables"], self.cusum_columns)):
            order, sigma = p["order"][v], p["sigma"][v]
            if not np.isfinite(sigma) or sigma <= 0 or i < order:   # the file-mode series starts at the scoring period
                continue
            prediction = sum(c * self.residuals[t - 1 - lag, j] for lag, c in enumerate(p["coef"][v]))
            white[k] = (today[k] - prediction) / sigma
        ok = np.isfinite(white)
        slack = p["slack"]
        self.cusum_up = np.where(ok, np.maximum(0.0, self.cusum_up + np.where(ok, white, 0.0) - slack), self.cusum_up)
        self.cusum_down = np.where(ok, np.minimum(0.0, self.cusum_down + np.where(ok, white, 0.0) + slack), self.cusum_down)
        stat = float(max(self.cusum_up.max(), (-self.cusum_down).max()))
        alarm = stat > p["threshold"]
        if alarm:
            self.cusum_up, self.cusum_down = np.zeros(today.size), np.zeros(today.size)
        if not np.isfinite(today).all():
            return np.nan, False
        return stat, alarm

    def _mahalanobis_today(self, t: int) -> tuple[float, bool]:
        p = self.params["mahalanobis"]
        x = self.residuals[t, self.maha_columns]
        if not np.isfinite(x).all():
            return np.nan, False
        z = (x - p["center"]) / p["scale"]
        d2 = max(float(np.linalg.solve(p["cov"], z) @ z), 0.0)
        return d2, d2 > p["threshold"]

    def _gap_scales(self) -> dict[str, float]:
        """Each station's 95th percentile of its 7- and 30-day gaps on the training years (detect/fusion.py)."""
        frame = pd.DataFrame(self.residuals[: self.first, self.gap_columns])
        scales = {}
        for name, (days, need) in GAP_WINDOWS.items():
            history = frame.rolling(days, min_periods=need).mean().abs().max(axis=1).dropna()
            scales[name] = max(float(history.quantile(0.95)), 1e-6) if len(history) >= 180 else 1.0
        return scales

    def _gap_today(self, t: int, name: str) -> float:
        days, need = GAP_WINDOWS[name]
        window = self.residuals[max(0, t - days + 1) : t + 1][:, self.gap_columns]
        count = np.isfinite(window).sum(axis=0)
        means = [float(np.nansum(window[:, k]) / count[k]) for k in range(window.shape[1]) if count[k] >= need]
        if not means:
            return 0.0
        return float(np.clip(max(abs(m) for m in means) / self.gap_scale[name], 0, 5))

    def _score_day(self, i: int) -> dict:
        t = self.first + i
        if self.gap_scale is None:
            self.gap_scale = self._gap_scales()
        p = self.params
        cusum, cusum_alarm = self._cusum_today(i, t)
        self.cusum_flags[i] = int(cusum_alarm)
        maha, maha_alarm = self._mahalanobis_today(t)
        trend, replay = self.trend[i], self.replay[i]
        trend_alarm = bool(np.isfinite(trend) and trend > p["trend"]["threshold"])
        replay_alarm = bool(np.isfinite(replay) and replay < p["replay"]["threshold"])
        features = {
            "cusum_ratio": 0.0 if np.isnan(cusum) else float(np.clip(cusum / p["cusum"]["threshold"], 0, 3)),
            "cusum_recent": float(self.cusum_flags[max(0, i - self.persistence + 1) : i + 1].sum()),
            "maha_log": 0.0 if np.isnan(maha) else float(np.log1p(maha / p["mahalanobis"]["threshold"])),
            "replay_log": -5.0 if np.isnan(replay) else float(np.clip(np.log(p["replay"]["threshold"] / max(replay, 1e-3)), -5, 5)),
            "trend_ratio": 0.0 if np.isnan(trend) else float(np.clip(trend / p["trend"]["threshold"], 0, 3)),
            "gap7": self._gap_today(t, "gap7"), "gap30": self._gap_today(t, "gap30"),
            "m_flag": 0.0, "m_recent": 0.0,
        }
        x = np.array([[features[name] for name in self.fusion.feature_names]])
        probability = float(self.fusion.model.predict_proba(x)[0, 1])
        if not self.held[i]:
            rate = self.fall_rate if probability > self.risk else self.recovery_rate
            self.risk += rate * (probability - self.risk)
        trust = 1.0 - self.risk
        if trust < self.bands.quarantine:
            self.band = trust_score.QUARANTINED
        elif self.band == trust_score.QUARANTINED and trust < self.bands.deweight:
            pass
        elif trust < self.bands.deweight:
            self.band = trust_score.DEWEIGHTED
        else:
            self.band = trust_score.TRUSTED
        self.trust_by_day[i], self.band_by_day[i] = trust, self.band
        evidence = "replay_log" if replay_alarm else self.fusion.feature_names[int(np.argmax(x[0] * self.fusion.model.coef_[0]))]
        alarms = {"cusum": cusum_alarm, "trend": trend_alarm, "replay": replay_alarm, "mahalanobis": maha_alarm}
        # For the dashboard only: how close each detector is to its limit (1.0 = at the limit).
        meters = {"cusum": features["cusum_ratio"], "trend": features["trend_ratio"],
                  "replay": 0.0 if not np.isfinite(replay) else float(np.clip(p["replay"]["threshold"] / max(replay, 1e-3), 0, 3)),
                  "mahalanobis": 0.0 if np.isnan(maha) else float(np.clip(maha / p["mahalanobis"]["threshold"], 0, 3))}
        return {"station": self.pack.slug, "day": str(self.scoring_days[i].date()), "probability": probability,
                "trust": trust, "band": self.band, "evidence": REASONS.get(evidence, evidence), "alarms": alarms,
                "meters": meters, "alarm": any(alarms[name] for name in self.combined), "held": bool(self.held[i])}

    def expected(self, day: str) -> dict[str, float | None]:
        """What the calibrated NASA POWER witness expects this station to read.  For the dashboard chart."""
        t = self.day_index.get(pd.Timestamp(day))
        out: dict[str, float | None] = {v: None for v in VARIABLES}
        if t is None:
            return out
        for variable, value in zip(VARIABLES, self.reference.iloc[t].to_numpy(dtype=float)):
            if np.isfinite(value):
                out[variable] = float(value)
        return out


class LiveBrain:
    """One StationBrain per station, loaded from a folder of checked model packs."""

    def __init__(self, folder: str | Path):
        folder = Path(folder)
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        # joblib files can run code when loaded, so a file that does not match its checksum is never opened.
        for name, expected in manifest["sha256"].items():
            if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"{name} does not match its checksum")
        saved = joblib.load(folder / FUSION_FILE)["s_only"]
        self.stations: dict[str, StationBrain] = {}
        for station in STATIONS:
            pack: ModelPack = joblib.load(folder / f"{station.slug}.joblib")
            self.stations[station.slug] = StationBrain(pack, saved["model"], saved["bands"])
        # The neighbour check is a separate alert: it reads the readings but never changes trust.
        self.neighbour_models = joblib.load(folder / NEIGHBOURS_FILE) if NEIGHBOURS_FILE in manifest["sha256"] else None
        self.watch = NeighbourWatch(self.neighbour_models) if self.neighbour_models else None

    def fresh(self) -> None:
        """Empty brains with the same fitted models, for a demo reset."""
        self.stations = {slug: StationBrain(b.pack, b.fusion, b.bands) for slug, b in self.stations.items()}
        self.watch = NeighbourWatch(self.neighbour_models) if self.neighbour_models else None
