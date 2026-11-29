"""Download the two held-out sites, store them with checksums, and print coverage counts only.

    python scripts/lock_heldout.py          (from the repository root)

The sites were chosen before any of their measurements were seen, and none of them is used in development:
  A  AZMET Yuma Valley (az02): low, hot desert
  B  FAWN Homestead (440): subtropical, humid

Rule: nobody opens, plots or tunes on data/heldout/. A site is opened once, for its blind rehearsal, and is no
longer held out after that. This script never prints a measured value.

Kansas Mesonet is deliberately absent: its policy forbids automated data ingesting without written consent.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import requests

from sensorguard.data.cache import load_if_valid, save_with_checksum
from sensorguard.data.power import fetch_power_daily
from sensorguard.data.stations import fetch_azmet_daily

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "heldout"
START, END = "2021-01-01", "2025-12-31"
YEARS = range(2021, 2026)

AZMET = {"station": "az02", "name": "Yuma Valley", "lat": 32.71, "lon": -114.7}
FAWN = {"station": 440, "name": "Homestead", "lat": 25.5126, "lon": -80.5031}
FAWN_URL = "https://fawn.ifas.ufl.edu/data/fawnpub/15_minute_obs/BY_STATION/Homestead_440/{year}.csv"
READINGS_PER_DAY = 96


def share_complete(table: pd.DataFrame) -> float:
    """Share of the days from START to END on which every variable is present."""
    days = pd.date_range(START, END)
    frame = table.copy()
    frame.index = pd.to_datetime(frame.index)
    return float(frame.reindex(days).notna().all(axis=1).mean())


def lock_fawn() -> list[tuple[int, float]]:
    folder, coverage = OUT / "fawn", []
    for year in YEARS:
        name = f"fawn_homestead_440_{year}.csv"
        path = load_if_valid(folder, name)
        if path is None:
            reply = requests.get(FAWN_URL.format(year=year), timeout=180)
            reply.raise_for_status()
            path = save_with_checksum(folder, name, reply.content, source=FAWN_URL.format(year=year))
        stamps = pd.read_csv(io.BytesIO(path.read_bytes()), usecols=["Date Time"], dtype=str)["Date Time"]
        readings = int(stamps.str.contains(" ", na=False).sum())
        days = len(pd.date_range(f"{year}-01-01", f"{year}-12-31"))
        coverage.append((year, readings / (days * READINGS_PER_DAY)))
    return coverage


def main() -> int:
    azmet = fetch_azmet_daily(AZMET["station"], START, END, cache_dir=OUT / "stations")
    print(f"A  AZMET {AZMET['name']}: {share_complete(azmet):.1%} of days complete")
    for year, share in lock_fawn():
        print(f"B  FAWN {FAWN['name']} {year}: {share:.1%} of 15-minute readings present")
    for site in (AZMET, FAWN):
        power = fetch_power_daily(site["lat"], site["lon"], START, END, cache_dir=OUT / "power")
        print(f"   NASA POWER at {site['name']}: {share_complete(power):.1%} of days complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
