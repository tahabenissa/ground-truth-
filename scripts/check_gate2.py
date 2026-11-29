"""Gate 2 of the Phase 2 plan, on real containers: a full year of clean data through the live brain.

    python scripts/check_gate2.py

It runs 2024 from 1 January at 2 simulated days per second (twice the demo speed) and compares every live score with
file mode.  It uses its own Compose project on port 8091, so a demo running on port 8090 is not touched.
Writes results/live/gate2.json.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from check_isolation import CHECK_ENV, CHECK_URL

from sensorguard import assess as file_mode
from sensorguard.detect import trust_score
from sensorguard.detect.statistical import alarm_events
from sensorguard.live.brain import VARIABLES, trust_with_holds
from sensorguard.live.contract import STATIONS

ROOT = Path(__file__).resolve().parents[1]
URL = CHECK_URL
OUT = ROOT / "results" / "live" / "gate2.json"
FULL_YEAR = {"DEMO_START": "2024-01-01", "LIVE_DATA_DIR": "./live/data/full-year", "DAYS_PER_SECOND": "2"}
SPLIT = {"train_start": "2021-01-01", "train_end": "2023-12-31",
         "validation_start": "2024-01-01", "validation_end": "2024-12-31"}
SLUGS = [s.slug for s in STATIONS]
DEMO_WINDOW = ("2024-06-15", "2024-09-14")      # about 90 s on stage at 1 day per second
results: list[dict] = []


def compose(*args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    full = {k: v for k, v in os.environ.items() if k not in FULL_YEAR}
    return subprocess.run(["docker", "compose", "--profile", "sensors", *args], cwd=ROOT, env={**full, **CHECK_ENV, **(env or {})},
                          capture_output=True, text=True, check=check)


def state() -> dict:
    return requests.get(f"{URL}/api/state", timeout=5).json()


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def wait_for(condition, timeout: float, every: float = 0.25):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            value = condition(state())
        except (requests.RequestException, ValueError):
            value = None
        if value:
            return value
        time.sleep(every)
    return None


def live_table(slug: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    trust = pd.DataFrame(requests.get(f"{URL}/api/trust/{slug}", timeout=10).json()["days"])
    trust.index = pd.to_datetime(trust.pop("day"))
    rows = requests.get(f"{URL}/api/readings/{slug}", timeout=10).json()["readings"]
    readings = pd.DataFrame([r["values"] for r in rows], index=pd.to_datetime([r["day"] for r in rows]))[VARIABLES]
    return trust, readings.astype(float)


def history(slug: str) -> pd.DataFrame:
    frame = pd.read_csv(ROOT / "live" / "data" / "full-year" / "base" / f"{slug}.csv", parse_dates=["date"]).set_index("date")
    return frame[VARIABLES].astype(float)


def compare_with_file_mode(slug: str, live: pd.DataFrame, readings: pd.DataFrame) -> dict:
    """File mode on exactly what the base station received, with held days treated as in the live brain."""
    pack = joblib.load(ROOT / "live" / "models" / f"{slug}.joblib")
    days = pd.date_range("2021-01-01", "2024-12-31", name="date")
    series = pd.concat([history(slug), readings]).reindex(days)
    reference = file_mode.assess(series, pack.power.reindex(days), pack.latitude, pack.longitude, SPLIT)
    tc = pack.trust_config["trust"]
    held = series.loc[reference.probability.index].isna().all(axis=1).to_numpy()
    expected = pd.Series(trust_with_holds(reference.probability.to_numpy(), held, tc["fall_rate"], tc["recovery_rate"]),
                         index=reference.probability.index)
    band = trust_score.band_series(expected, reference.bands)
    index = live.index
    return {
        "days": len(index),
        "probability": float(np.abs(live["probability"] - reference.probability.loc[index]).max()),
        "trust": float(np.abs(live["trust"] - expected.loc[index]).max()),
        "bands_different": int((live["band"] != band.loc[index]).sum()),
        "alarms_different": int((live["alarm"].astype(int) != reference.detectors["flag"].loc[index]).sum()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="no longer needed: the check has its own Compose project")
    parser.parse_args()
    warnings.filterwarnings("ignore")

    subprocess.run([sys.executable, "scripts/prepare_live_data.py"], cwd=ROOT, check=True, capture_output=True,
                   env={**os.environ, "DEMO_START": "2024-01-01", "LIVE_DATA_DIR": "live/data/full-year"})
    compose("down", "-v")
    started = time.perf_counter()
    compose("up", "-d", "--wait", "base", env=FULL_YEAR)
    print(f"      base station ready in {time.perf_counter() - started:.1f} s", flush=True)
    compose("up", "-d", *[f"sensor-{s}" for s in SLUGS], env=FULL_YEAR)

    max_waiting, end = 0, time.monotonic() + 420
    while time.monotonic() < end:
        s = state()
        max_waiting = max(max_waiting, s["scoring"]["waiting"])
        if s["clock"]["finished"]:
            break
        time.sleep(0.5)
    s = state()
    check("A full year flows from the 5 sensors", s["clock"]["finished"], f"last day {s['clock']['day']}")
    settled = wait_for(lambda x: x["scoring"]["waiting"] == 0 and
                       all(a["day"] == "2024-12-31" for a in x["assessments"].values()) and len(x["assessments"]) == 5, 60)
    check("Every station is scored up to the last day", settled is not None)

    totals, alarm_rate, clean_red, clean_orange, ms = {}, {}, {}, {}, []
    not_green_in_demo = {}
    for slug in SLUGS:
        live, readings = live_table(slug)
        totals[slug] = compare_with_file_mode(slug, live, readings)
        not_green_in_demo[slug] = int((live.loc[DEMO_WINDOW[0]:DEMO_WINDOW[1], "band"] != "trusted").sum())
        alarm_rate[slug] = alarm_events(live["alarm"]) / (len(live) / 366)
        clean_red[slug] = int((live["band"] == "quarantined").sum())
        clean_orange[slug] = int((live["band"] == "de-weighted").sum())
        ms += live["score_ms"].tolist()
    days = sum(t["days"] for t in totals.values())
    check("Enough days were scored", days >= 5 * 360, f"{days} station-days")
    check("Live probability equals file mode", max(t["probability"] for t in totals.values()) < 1e-9,
          f"largest difference {max(t['probability'] for t in totals.values()):.1e}")
    check("Live trust equals file mode", max(t["trust"] for t in totals.values()) < 1e-9,
          f"largest difference {max(t['trust'] for t in totals.values()):.1e}")
    check("Live bands equal file mode", sum(t["bands_different"] for t in totals.values()) == 0,
          f"{sum(t['bands_different'] for t in totals.values())} days different")
    check("Live alarms equal file mode", sum(t["alarms_different"] for t in totals.values()) == 0,
          f"{sum(t['alarms_different'] for t in totals.values())} days different")

    mean_alarms = statistics.mean(alarm_rate.values())
    check("With no attack, the alarm rate matches Phase 1 (about 4.7 per station-year)", 1.0 <= mean_alarms <= 9.4,
          f"mean {mean_alarms:.1f}: " + ", ".join(f"{k} {v:.0f}" for k, v in alarm_rate.items()))
    print(f"      clean days shown red: {clean_red}", flush=True)
    print(f"      clean days shown orange: {clean_orange}", flush=True)
    check(f"With no attack, every station stays green during the demo window ({DEMO_WINDOW[0]} to {DEMO_WINDOW[1]})",
          not any(not_green_in_demo.values()), f"days not green: {not_green_in_demo}")

    ms.sort()
    median, p99 = ms[len(ms) // 2], ms[int(len(ms) * 0.99)]
    check("Scoring keeps up with the clock at twice the demo speed", max_waiting <= 15 and p99 * 5 < 1000,
          f"median {median:.0f} ms, 99 % under {p99:.0f} ms per station-day, longest queue {max_waiting}")

    before = {slug: (a["trust"], a["band"]) for slug, a in state()["assessments"].items()}
    compose("restart", "base", env=FULL_YEAR)
    wait_for(lambda x: len(x["assessments"]) == 5, 90)
    after = {slug: (a["trust"], a["band"]) for slug, a in state()["assessments"].items()}
    check("A base-station restart keeps every trust and band",
          before.keys() == after.keys() and all(abs(before[k][0] - after[k][0]) < 1e-9 and before[k][1] == after[k][1]
                                                for k in before))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"days_per_second": 2, "checks": results, "by_station": totals,
                               "alarms_per_station_year": alarm_rate, "clean_days_red": clean_red,
                               "clean_days_orange": clean_orange, "not_green_in_demo_window": not_green_in_demo,
                               "score_ms": {"median": median, "p99": p99}},
                              indent=2) + "\n", encoding="utf-8")
    compose("down", "-v")
    failed = [r for r in results if not r["passed"]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
