"""Fit one model pack per station for the live base station.

    python scripts/prepare_live_data.py      (once, first)
    python scripts/train_fusion.py           (once, gives results/models_fusion_causal)
    python scripts/build_live_models.py

Offline.  Each pack holds the calibration against NASA POWER and detector S, fitted on that station's clean
2021-2023 data only, plus its NASA POWER witness.  Output (ignored by Git): live/models/, with SHA-256 checksums.
Detector M is not used: like the jury's hidden site, these stations are not among the three it was trained on.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import shutil
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sensorguard import assess as file_mode
from sensorguard import pipeline as pl
from sensorguard import schema
from sensorguard.data.power import fetch_power_daily
from sensorguard.detect import neighbours as nb
from sensorguard.detect import statistical
from sensorguard.eval.trust_eval import load_trust_config
from sensorguard.live.brain import (
    FUSION_FILE, MANIFEST, NEIGHBOURS_FILE, VARIABLES, ModelPack, detector_config, portable,
)
from sensorguard.live.contract import DEMO_END, HISTORY_START, STATIONS
from sensorguard.processing.detector_s.base import load_detector_config

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "live" / "data" / "base"
CACHE = ROOT / "data" / "raw" / "neighbours"
OUT = ROOT / "live" / "models"
NEIGHBOUR_FUSION = ROOT / "results" / "neighbours" / "neighbour_fusion.joblib"
FILL_LIMITS = {"temp_c": (-40, 50), "rh_pct": (1, 100), "wind_ms": (0, 40), "precip_mm": (0, 300), "solar_mj_m2": (0, 40)}


def read_history(slug: str) -> pd.DataFrame:
    with (HISTORY / f"{slug}.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    frame = pd.DataFrame({v: [float(r[v]) if r[v] != "" else np.nan for r in rows] for v in VARIABLES},
                         index=pd.to_datetime([r["date"] for r in rows]))
    frame.index.name = "date"
    return frame


def read_power(latitude: float, longitude: float) -> pd.DataFrame:
    power = fetch_power_daily(latitude, longitude, HISTORY_START, DEMO_END, cache_dir=CACHE, offline=True)
    power = power.rename(columns={schema.TEMP: "temp_c", schema.HUMIDITY: "rh_pct", schema.WIND: "wind_ms",
                                  schema.RAIN: "precip_mm", schema.SOLAR: "solar_mj_m2"})[VARIABLES].astype(float)
    power.index = pd.to_datetime(power.index).normalize()
    power.index.name = "date"
    for column, (low, high) in FILL_LIMITS.items():     # same limits as data/scripts/clean.py
        s = power[column]
        if column == "rh_pct":
            s = s.mask((s > high) & (s <= high + 5), high)
        power[column] = s.mask(s.notna() & ~s.between(low, high))
    return power.round(3)


def main() -> int:
    prep = portable(copy.deepcopy(pl.load_config()))
    prep["variables"] = {v: s for v, s in prep["variables"].items() if v in VARIABLES}
    split = dict(prep["split"])
    prep["split"] = split
    detectors = detector_config(load_detector_config())
    trust = load_trust_config()
    OUT.mkdir(parents=True, exist_ok=True)

    names = [FUSION_FILE]
    shutil.copyfile(file_mode.FUSION_FILE, OUT / FUSION_FILE)
    for station in STATIONS:
        history, power = read_history(station.slug), read_power(station.latitude, station.longitude)
        days = pd.date_range(HISTORY_START, DEMO_END, freq="D", name="date")
        series = history.reindex(days)
        fitted = pl.prepare(series, power.reindex(days), prep)
        model = statistical.fit(fitted.reference, series, split, detectors)
        pack = ModelPack(station.slug, station.latitude, station.longitude, power, fitted.calibration, prep, detectors,
                         model, trust)
        joblib.dump(pack, OUT / f"{station.slug}.joblib", compress=3)
        names.append(f"{station.slug}.joblib")
        thresholds = {det.name: round(float(p["threshold"]), 3) for det, p in model.fitted}
        print(f"{station.name:16s} fitted on {split['train_start']} to {split['train_end']}, limits {thresholds}")
    if NEIGHBOUR_FUSION.exists():       # the separate neighbour alert (scripts/eval_neighbours.py trains its fusion)
        days = pd.date_range(HISTORY_START, DEMO_END, freq="D", name="date")
        series = {s.slug: read_history(s.slug).reindex(days) for s in STATIONS}
        models = {}
        for slug, own in series.items():
            median = nb.neighbour_median([other for name, other in series.items() if name != slug])
            models[slug] = nb.fit(own, median, split["train_start"], split["train_end"], detectors)
        final = joblib.load(NEIGHBOUR_FUSION)
        joblib.dump({"models": models, "fusion": final["model"], "bands": final["bands"], "trust": trust["trust"],
                     "persistence_days": trust["fusion"]["persistence_days"]}, OUT / NEIGHBOURS_FILE, compress=3)
        names.append(NEIGHBOURS_FILE)
        print("neighbour check saved")
    checksums = {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest() for name in names}
    (OUT / MANIFEST).write_text(json.dumps({"sha256": checksums}, indent=2) + "\n", encoding="utf-8")
    print(f"{len(STATIONS)} model packs saved in {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
