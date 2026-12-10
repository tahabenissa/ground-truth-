"""The neighbour check of the live network: a separate, explainable alert.

It never changes a station's trust or color.  In the Stage 4 evaluation, putting the neighbours into the decision raised
the number of clean days that were not green (docs/phase2/4.4-measure-the-gain.md), so they only report:

    agree        the station moves with its neighbours
    doubt        it is drifting away from them
    disagree     it clearly stands apart from them
    unavailable  fewer than two neighbours can vote today

A neighbour votes on a day only if it sent a reading that day and was not quarantined the day before, so a station
cannot be judged by a liar and stations cannot judge each other in a circle.  The rain check runs here too.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from sensorguard.detect import fusion, neighbours as nb, rain_check, trust_score

from . import contract
from .contract import STATIONS

VARIABLES = list(contract.VARIABLES)
RAIN = VARIABLES.index("precip_mm")
MONITORED_COLUMNS = [VARIABLES.index(v) for v in nb.MONITORED]
STATUS = {trust_score.TRUSTED: "agree", trust_score.DEWEIGHTED: "doubt", trust_score.QUARANTINED: "disagree"}
WORDS = {"temp_c": "temperature", "rh_pct": "humidity", "wind_ms": "wind", "solar_mj_m2": "solar radiation"}
HISTORY_START, SCORING_START, LAST_DAY = "2021-01-01", "2024-01-01", "2024-12-31"
WARM_UP_DAYS = 31


class StationWatch:
    """The neighbour evidence of one station, updated one day at a time (same formulas as detect/neighbours.py)."""

    def __init__(self, slug: str, model: nb.NeighbourModel, fusion_model: fusion.FusionModel, bands: trust_score.Bands,
                 total_days: int, first: int, persistence: int, fall_rate: float, recovery_rate: float):
        self.slug, self.model, self.fusion, self.bands = slug, model, fusion_model, bands
        self.first, self.persistence, self.fall_rate, self.recovery_rate = first, persistence, fall_rate, recovery_rate
        self.residuals = np.full((total_days, len(nb.MONITORED)), np.nan)
        self.flags = np.zeros(total_days - first, dtype=int)
        self.up = np.zeros(len(nb.MONITORED))
        self.down = np.zeros(len(nb.MONITORED))
        self.risk = 0.0
        self.band = trust_score.TRUSTED

    def _cusum(self, t: int) -> tuple[float, bool]:
        p = self.model.cusum
        today = self.residuals[t]
        white = np.full(today.size, np.nan)
        for k, v in enumerate(p["variables"]):
            order, sigma = p["order"][v], p["sigma"][v]
            if not np.isfinite(sigma) or sigma <= 0 or t - self.first < order:
                continue
            prediction = sum(c * self.residuals[t - 1 - lag, k] for lag, c in enumerate(p["coef"][v]))
            white[k] = (today[k] - prediction) / sigma
        ok = np.isfinite(white)
        slack = p["slack"]
        self.up = np.where(ok, np.maximum(0.0, self.up + np.where(ok, white, 0.0) - slack), self.up)
        self.down = np.where(ok, np.minimum(0.0, self.down + np.where(ok, white, 0.0) + slack), self.down)
        stat = float(max(self.up.max(), (-self.down).max()))
        alarm = stat > p["threshold"]
        if alarm:
            self.up, self.down = np.zeros(today.size), np.zeros(today.size)
        if not np.isfinite(today).all():
            return np.nan, False
        return stat, alarm

    def _gap(self, t: int, name: str) -> float:
        days, need = nb.GAP_WINDOWS[name]
        window = self.residuals[max(0, t - days + 1) : t + 1]
        count = np.isfinite(window).sum(axis=0)
        means = [float(np.nansum(window[:, k]) / count[k]) for k in range(window.shape[1]) if count[k] >= need]
        if not means:
            return 0.0
        return float(np.clip(max(abs(m) for m in means) / self.model.gap_scale[name], 0, 5))

    def step(self, t: int, voters: int) -> dict:
        i = t - self.first
        cusum, alarm = self._cusum(t)
        self.flags[i] = int(alarm)
        today = self.residuals[t]
        available = bool(np.isfinite(today).any())
        features = {
            "n_cusum_ratio": 0.0 if np.isnan(cusum) else float(np.clip(cusum / self.model.cusum["threshold"], 0, 3)),
            "n_cusum_recent": float(self.flags[max(0, i - self.persistence + 1) : i + 1].sum()),
            "n_gap7": self._gap(t, "n_gap7"), "n_gap30": self._gap(t, "n_gap30"),
            "n_today": float(np.clip(np.nanmax(np.abs(today)) / self.model.today_scale, 0, 5)) if available else 0.0,
        }
        x = np.array([[features[name] for name in self.fusion.feature_names]])
        probability = float(self.fusion.model.predict_proba(x)[0, 1])
        if available:
            rate = self.fall_rate if probability > self.risk else self.recovery_rate
            self.risk += rate * (probability - self.risk)
        trust = 1.0 - self.risk
        if trust < self.bands.quarantine:
            self.band = trust_score.QUARANTINED
        elif not (self.band == trust_score.QUARANTINED and trust < self.bands.deweight):
            self.band = trust_score.DEWEIGHTED if trust < self.bands.deweight else trust_score.TRUSTED

        recent = self.residuals[max(0, t - 6) : t + 1]
        variable = None
        if np.isfinite(recent).any():
            with np.errstate(invalid="ignore"):
                counts = np.isfinite(recent).sum(axis=0)
                means = np.where(counts > 0, np.nansum(recent, axis=0) / np.maximum(counts, 1), 0.0)
            variable = WORDS[nb.MONITORED[int(np.argmax(np.abs(means)))]]
        return {"station": self.slug, "status": STATUS[self.band] if voters >= nb.MINIMUM_VOTERS else "unavailable",
                "trust": trust, "voters": voters, "variable": variable}


class NeighbourWatch:
    def __init__(self, saved: dict[str, Any]):
        self.days = pd.date_range(HISTORY_START, LAST_DAY, freq="D", name="date")
        self.day_text = [d.strftime("%Y-%m-%d") for d in self.days]
        self.index = {d: t for t, d in enumerate(self.day_text)}
        self.first = self.index[SCORING_START]
        self.month = self.days.month.to_numpy() - 1
        self.slugs = [s.slug for s in STATIONS]
        total = len(self.days)
        self.values = {s: np.full((total, len(VARIABLES)), np.nan) for s in self.slugs}
        self.red = {s: np.zeros(total, dtype=bool) for s in self.slugs}     # quarantined on that day
        self.strikes = {s: np.zeros(total, dtype=bool) for s in rain_check.CLOSE_NEIGHBOURS}
        tc = saved["trust"]
        self.stations = {s: StationWatch(s, saved["models"][s], saved["fusion"], saved["bands"], total, self.first,
                                         int(saved["persistence_days"]), tc["fall_rate"], tc["recovery_rate"])
                         for s in self.slugs}
        self.done = self.first - WARM_UP_DAYS - 1       # the rolling windows need only the last month before scoring

    def add_reading(self, slug: str, day: str, values: list[float | None]) -> None:
        self.values[slug][self.index[day]] = [np.nan if v is None else v for v in values]

    def note_band(self, slug: str, day: str, band: str) -> None:
        self.red[slug][self.index[day]] = band == trust_score.QUARANTINED

    def _voters(self, slug: str, t: int) -> list[str]:
        out = []
        for other in self.slugs:
            if other != slug and np.isfinite(self.values[other][t]).any() and not (t > 0 and self.red[other][t - 1]):
                out.append(other)
        return out

    def _residual(self, slug: str, voters: list[str], t: int) -> np.ndarray:
        model = self.stations[slug].model
        own = self.values[slug][t, MONITORED_COLUMNS]
        out = np.full(len(nb.MONITORED), np.nan)
        if len(voters) < nb.MINIMUM_VOTERS:
            return out
        stack = np.stack([self.values[o][t, MONITORED_COLUMNS] for o in voters])
        for k, v in enumerate(nb.MONITORED):
            available = stack[:, k][np.isfinite(stack[:, k])]
            if available.size >= nb.MINIMUM_VOTERS:
                out[k] = (own[k] - float(np.median(available)) - model.offset[v][self.month[t]]) / model.spread[v][self.month[t]]
        return out

    def expected(self, slug: str, day: str) -> dict[str, float | None]:
        """What the voting neighbours say this station should read.  For the dashboard chart."""
        out: dict[str, float | None] = {v: None for v in nb.MONITORED}
        t = self.index.get(day)
        if t is None:
            return out
        voters = self._voters(slug, t)
        if len(voters) < nb.MINIMUM_VOTERS:
            return out
        model = self.stations[slug].model
        stack = np.stack([self.values[o][t, MONITORED_COLUMNS] for o in voters])
        for k, variable in enumerate(nb.MONITORED):
            available = stack[:, k][np.isfinite(stack[:, k])]
            if available.size >= nb.MINIMUM_VOTERS:
                value = float(np.median(available)) + float(model.offset[variable][self.month[t]])
                out[variable] = value if np.isfinite(value) else None
        return out

    def _rain_alarm(self, slug: str, t: int) -> bool:
        close = rain_check.CLOSE_NEIGHBOURS.get(slug)
        if close is None:
            return False
        own = self.values[slug][t, RAIN]
        usable = all(not (t > 0 and self.red[o][t - 1]) for o in close)
        wet = usable and all(self.values[o][t, RAIN] >= rain_check.WET_MM for o in close)
        self.strikes[slug][t] = bool(wet and own < rain_check.DRY_MM)
        return int(self.strikes[slug][max(0, t - rain_check.WINDOW_DAYS + 1) : t + 1].sum()) >= rain_check.STRIKES

    def evaluate(self, day: str) -> list[dict]:
        """Judge every station for a day, once all its readings had time to arrive."""
        t = self.index[day]
        if t <= self.done:
            return []
        results = []
        for current in range(self.done + 1, t + 1):
            results = []
            for slug in self.slugs:
                voters = self._voters(slug, current)
                watch = self.stations[slug]
                watch.residuals[current] = self._residual(slug, voters, current)
                rain_alarm = self._rain_alarm(slug, current)
                if current >= self.first:
                    result = watch.step(current, len(voters))
                    has_reading = bool(np.isfinite(self.values[slug][current]).any())
                    if not has_reading:
                        result["status"] = "unavailable"
                    # Who voted: neighbours with a reading that day and not quarantined the day before (shown, not stored).
                    results.append({**result, "day": self.day_text[current], "rain_alarm": rain_alarm,
                                    "has_reading": has_reading, "voted": voters})
        self.done = t
        return results

    def load(self, rows: dict[str, dict[str, list[float | None]]], bands: dict[str, dict[str, str]],
             through: str | None) -> list[dict]:
        """Rebuild from what the base station stored, up to and including ``through``."""
        for slug, known in rows.items():
            for day, values in known.items():
                self.add_reading(slug, day, values)
        for slug, known in bands.items():
            for day, band in known.items():
                self.note_band(slug, day, band)
        return self.evaluate(through) if through is not None else []

    # ---------------------------------------------------------------- restart

    def snapshot(self) -> dict:
        """The exact state after the last judged day.  A reading that arrived late must not change a past verdict."""
        t = self.done
        start = max(0, t - WARM_UP_DAYS + 1)
        stations = {}
        for slug, watch in self.stations.items():
            stations[slug] = {"up": watch.up.tolist(), "down": watch.down.tolist(), "risk": watch.risk, "band": watch.band,
                              "flags": watch.flags[: max(t - self.first + 1, 0)].tolist(),
                              "residuals": watch.residuals[start : t + 1].tolist()}
        strikes = {slug: flags[start : t + 1].astype(int).tolist() for slug, flags in self.strikes.items()}
        return {"done": t, "start": start, "stations": stations, "strikes": strikes}

    def restore(self, saved: dict) -> None:
        self.done = int(saved["done"])
        start = int(saved["start"])
        for slug, state in saved["stations"].items():
            watch = self.stations[slug]
            watch.up, watch.down = np.array(state["up"], dtype=float), np.array(state["down"], dtype=float)
            watch.risk, watch.band = float(state["risk"]), state["band"]
            flags = np.array(state["flags"], dtype=int)
            watch.flags[: flags.size] = flags
            watch.residuals[start : self.done + 1] = np.array(state["residuals"], dtype=float)
        for slug, flags in saved["strikes"].items():
            self.strikes[slug][start : self.done + 1] = np.array(flags, dtype=bool)
