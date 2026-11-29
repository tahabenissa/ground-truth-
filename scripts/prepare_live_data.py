"""Split the cached Kansas data into what each container may see.

    python scripts/prepare_live_data.py

Offline: reads data/raw/neighbours only and downloads nothing. Writes (ignored by Git):

    live/data/sensors/<slug>.csv    demo days only, mounted in that sensor alone
    live/data/base/<slug>.csv       the days before the demo, for the base station's warm start
    live/data/base/manifest.json    checksums of the history files
    live/data/attack_scales.json    the size of "12 % of the range", read only by the attacker page

So the base station cannot read a day before a sensor sends it. The cleaning rules are those of
data/scripts/clean.py, and the result for Manhattan is checked against data/clean_2021_2024.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pandas as pd

from sensorguard.data.cache import load_if_valid
from sensorguard.live.contract import DEMO_END, DEMO_START, HISTORY_START, STATIONS, VARIABLES

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "raw" / "neighbours"
OUT = ROOT / os.environ.get("LIVE_DATA_DIR", "live/data")     # Gate 2 uses a separate full-year folder
CLEAN_MANHATTAN = ROOT / "data" / "clean_2021_2024" / "kansas_daily_clean.csv"

# Same limits and fill codes as data/scripts/clean.py.
LIMITS = {"temp_c": (-40, 50), "rh_pct": (1, 100), "wind_ms": (0, 40), "precip_mm": (0, 300), "solar_mj_m2": (0, 40)}
FILL_CODES = [-999, -9999, -99, 9999]


def clean_station(name: str) -> pd.DataFrame:
    file = f"kansas_{''.join(c if c.isalnum() else '_' for c in name)}_{HISTORY_START}_{DEMO_END}.csv"
    path = load_if_valid(CACHE, file)
    if path is None:
        raise FileNotFoundError(f"no valid cached file {file} in {CACHE}")
    raw = pd.read_csv(path, parse_dates=["TIMESTAMP"]).set_index("TIMESTAMP")
    df = pd.DataFrame({"temp_c": raw["TEMP2MAVG"], "rh_pct": raw["RELHUM2MAVG"], "wind_ms": raw["WSPD2MAVG"],
                       "precip_mm": raw["PRECIP"], "solar_mj_m2": raw["SRAVG"] * 0.0864}).astype(float)
    df.index = pd.to_datetime(df.index).normalize()
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="first")].reindex(pd.date_range(HISTORY_START, DEMO_END, freq="D"))
    for column, (low, high) in LIMITS.items():
        s = df[column]
        if column == "rh_pct":
            s = s.mask((s > high) & (s <= high + 5), high)
        bad = s.isin(FILL_CODES) | (s.notna() & ~s.between(low, high))
        if column == "rh_pct":
            bad |= s <= low
        df[column] = s.mask(bad)
    df.index.name = "date"
    return df[list(VARIABLES)].round(3)


def write(df: pd.DataFrame, path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = df.reset_index().to_csv(index=False, date_format="%Y-%m-%d", lineterminator="\n").encode("utf-8")
    path.write_bytes(content)
    return content


def main() -> int:
    start = pd.Timestamp(DEMO_START)
    checksums, scales = {}, {}
    for station in STATIONS:
        df = clean_station(station.name)
        if station.slug == "manhattan":
            reference = pd.read_csv(CLEAN_MANHATTAN, parse_dates=["date"]).set_index("date")[list(VARIABLES)]
            pd.testing.assert_frame_equal(df, reference, check_freq=False, check_names=False)
            print("Manhattan matches data/clean_2021_2024 exactly")
        sensor, history = df.loc[start:], df.loc[:start - pd.Timedelta(days=1)]
        write(sensor, OUT / "sensors" / f"{station.slug}.csv")
        content = write(history, OUT / "base" / f"{station.slug}.csv")
        checksums[f"{station.slug}.csv"] = hashlib.sha256(content).hexdigest()
        # The size of a "12 % of the range" attack, from clean days before the demo (attacks/labels.py).
        scales[station.slug] = {v: {"range": float(history[v].quantile(0.99) - history[v].quantile(0.01)),
                                    "std": float(history[v].std())} for v in VARIABLES}
        print(f"{station.name:16s} history {len(history)} days, demo {len(sensor)} days, "
              f"missing cells in demo {int(sensor.isna().sum().sum())}")
    manifest = {"before": DEMO_START, "sha256": checksums}
    (OUT / "base" / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (OUT / "attack_scales.json").write_text(json.dumps(scales, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
