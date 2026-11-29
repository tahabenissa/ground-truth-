"""Is a group of neighbouring stations a sharper witness than NASA POWER?  (Phase 2 plan, section 5)

Group: Kansas Mesonet stations around Manhattan (Manhattan, Rocky Ford, Ashland Bottoms, Rock Springs, Clay;
Konza Prairie only from October 2023, so it is the cold-start test case and not part of the comparison).

For each station and variable, on clean 2024 data, after removing the usual monthly offset learned on 2021-2023:
the natural day-to-day gap (robust spread, 1.4826 x MAD) to
  - NASA POWER at the station's point, and
  - the median of the other four stations (leave one out),
and how tall a 12 % step "of the value" is in those units (taller = easier to catch).
This measures the natural gap only. The detection gain must still be measured on the official attacks.

    python scripts/check_neighbours.py            uses the cached files in data/raw/neighbours
    python scripts/check_neighbours.py --online   downloads what is missing (Kansas Mesonet needs ksmesopy)

Writes results/neighbours/neighbours_vs_power.csv and prints the summary.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from sensorguard.data.power import fetch_power_daily
from sensorguard.data.stations import fetch_kansas_daily

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/neighbours"
OUT = ROOT / "results/neighbours"
STATIONS = OUT / "kansas_mesonet_stations.csv"  # Kansas Mesonet station list (ksmesopy.get_stations())
GROUP = ["Manhattan", "Rocky Ford", "Ashland Bottoms", "Rock Springs", "Clay"]
VARS = {"temp_c": "temperature", "humidity_pct": "humidity", "wind_ms": "wind", "solar_mj_m2_day": "solar"}
START, END = "2021-01-01", "2024-12-31"
TRAIN, TEST = slice("2021-01-01", "2023-12-31"), slice("2024-01-01", "2024-12-31")


def spread_after_offset(gap: pd.Series) -> float:
    """Robust spread of the 2024 gap after removing the monthly median offset learned on 2021-2023."""
    offset = gap.loc[TRAIN].groupby(gap.loc[TRAIN].index.month).median()
    g = (gap - offset.reindex(gap.index.month).to_numpy()).loc[TEST].dropna()
    return 1.4826 * float(np.median(np.abs(g - np.median(g))))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true", help="download missing files")
    offline = not ap.parse_args().online
    st = pd.read_csv(STATIONS).set_index("NAME")
    days = pd.date_range(START, END)
    data, power = {}, {}
    for name in GROUP:
        r = st.loc[name]
        data[name] = fetch_kansas_daily(name, START, END, cache_dir=CACHE, offline=offline).reindex(days)
        p = fetch_power_daily(r.LATITUDE, r.LONGITUDE, START, END, cache_dir=CACHE, offline=offline)
        p.index = pd.to_datetime(p.index)
        power[name] = p.reindex(days)

    rows = []
    for name in GROUP:
        others = [o for o in GROUP if o != name]
        for v, label in VARS.items():
            x = data[name][v]
            neigh = pd.concat([data[o][v] for o in others], axis=1).median(axis=1)
            sp_p, sp_n = spread_after_offset(x - power[name][v]), spread_after_offset(x - neigh)
            step = 0.12 * float(x.loc[TRAIN].abs().mean())  # 12 % of the value, average size
            rows.append(dict(station=name, variable=label,
                             corr_power=round(x.loc[TEST].corr(power[name][v].loc[TEST]), 3),
                             corr_neigh=round(x.loc[TEST].corr(neigh.loc[TEST]), 3),
                             spread_power=round(sp_p, 3), spread_neigh=round(sp_n, 3),
                             step_in_spreads_power=round(step / sp_p, 2), step_in_spreads_neigh=round(step / sp_n, 2),
                             sharper=round(sp_p / sp_n, 1)))
    out = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "neighbours_vs_power.csv", index=False)
    cols = ["corr_power", "corr_neigh", "step_in_spreads_power", "step_in_spreads_neigh", "sharper"]
    print(out.groupby("variable")[cols].median().to_string())

    same = {v: [n for n in GROUP if np.allclose(power[n][v], power["Manhattan"][v], equal_nan=True)] for v in VARS}
    print("\nStations with exactly the same NASA POWER series as Manhattan:")
    for v, names in same.items():
        print(f"  {VARS[v]:12s} {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
