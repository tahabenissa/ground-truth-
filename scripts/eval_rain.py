"""Stage 4: test the frozen rain rule once on 2024: false alarms on honest gauges, and covered gauges.

    python scripts/eval_rain.py

A covered gauge reads 0 mm for 60 days.  One attack starts every 7 days, on each of the three stations the rule covers.
Offline.  Writes results/neighbours/rain.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from sensorguard.detect import rain_check as rc

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "live" / "data" / "full-year"
OUT = ROOT / "results" / "neighbours" / "rain.json"
COVER_DAYS = 60


def rain_of(slug: str) -> pd.Series:
    parts = [pd.read_csv(DATA / kind / f"{slug}.csv", parse_dates=["date"]).set_index("date") for kind in ("base", "sensors")]
    return pd.concat(parts)["precip_mm"].astype(float).asfreq("D")


def events(flag: pd.Series) -> int:
    f = flag.to_numpy(dtype=bool)
    return int(f[0] + np.sum(f[1:] & ~f[:-1])) if f.size else 0


def main() -> int:
    rain = {s: rain_of(s) for s in rc.CLOSE_NEIGHBOURS}
    result = {"rule": {"wet_mm": rc.WET_MM, "dry_mm": rc.DRY_MM, "strikes": rc.STRIKES, "window_days": rc.WINDOW_DAYS},
              "stations": {}}
    delays, caught, total = [], 0, 0
    for slug, close in rc.CLOSE_NEIGHBOURS.items():
        near = [rain[o] for o in close]
        clean = rc.alarms(rc.strikes(rain[slug], near))
        row = {"false_alarms_2021_2023": events(clean.loc[:"2023-12-31"]), "false_alarms_2024": events(clean.loc["2024"])}
        got, runs = 0, 0
        for onset in pd.date_range("2024-01-01", pd.Timestamp("2024-12-31") - pd.Timedelta(days=COVER_DAYS - 1), freq="7D"):
            end = onset + pd.Timedelta(days=COVER_DAYS - 1)
            covered = rain[slug].copy()
            covered.loc[onset:end] = 0.0
            alarm = rc.alarms(rc.strikes(covered, near)).loc[onset:end]
            runs += 1
            if alarm.any():
                got += 1
                delays.append(int((alarm[alarm].index[0] - onset).days))
        row.update(covered_gauges=runs, caught=got)
        result["stations"][slug] = row
        caught, total = caught + got, total + runs
    result["covered_gauges"] = {"attacks": total, "caught": caught, "share": caught / total,
                                "median_days_to_alarm": float(np.median(delays)), "longest_days_to_alarm": int(max(delays))}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
