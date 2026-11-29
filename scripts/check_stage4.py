"""Stage 4 of the Phase 2 plan, on real containers: the neighbour alert and the rain check.

    python scripts/check_stage4.py

It uses a temporary copy of the data in which Clay signs a false temperature and Manhattan's rain gauge is covered, and
runs at 4 simulated days per second.  It uses its own Compose project on port 8091, so a demo running on port 8090 is
not touched.  Writes results/live/stage4.json.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

import pandas as pd
import requests
from check_isolation import CHECK_ENV, CHECK_URL

from sensorguard import pipeline as pl
from sensorguard.live.brain import VARIABLES
from sensorguard.live.contract import STATIONS

ROOT = Path(__file__).resolve().parents[1]
URL = CHECK_URL
SOURCE = ROOT / "live" / "data"
TEST_DATA = SOURCE / "stage4-test"
OUT = ROOT / "results" / "live" / "stage4.json"
ENV = {"LIVE_DATA_DIR": "./live/data/stage4-test", "DAYS_PER_SECOND": "4"}
SLUGS = [s.slug for s in STATIONS]
STEP_ONSET, COVER_START, COVER_END, CHECK_UNTIL = "2024-07-01", "2024-06-20", "2024-08-20", "2024-08-20"
results: list[dict] = []


def compose(*args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    full = {k: v for k, v in os.environ.items() if k not in ENV}
    return subprocess.run(["docker", "compose", "--profile", "sensors", *args], cwd=ROOT, env={**full, **CHECK_ENV, **(env or {})},
                          capture_output=True, text=True, check=check)


def state() -> dict:
    return requests.get(f"{URL}/api/state", timeout=5).json()


def checks_of(slug: str) -> pd.DataFrame:
    frame = pd.DataFrame(requests.get(f"{URL}/api/neighbours/{slug}", timeout=10).json()["days"])
    return frame.set_index(pd.to_datetime(frame.pop("day")))


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def wait_for(condition, timeout: float):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            value = condition(state())
        except (requests.RequestException, ValueError, KeyError):
            value = None
        if value:
            return value
        time.sleep(0.1)
    return None


def make_data() -> str:
    if TEST_DATA.exists():
        shutil.rmtree(TEST_DATA)
    (TEST_DATA / "sensors").mkdir(parents=True)
    shutil.copytree(SOURCE / "base", TEST_DATA / "base")
    for file in (SOURCE / "sensors").glob("*.csv"):
        shutil.copy(file, TEST_DATA / "sensors" / file.name)

    past = pd.read_csv(SOURCE / "base" / "clay.csv", parse_dates=["date"]).set_index("date")
    demo = pd.read_csv(SOURCE / "sensors" / "clay.csv", parse_dates=["date"]).set_index("date")
    series = pd.concat([past, demo])[VARIABLES].asfreq("D")
    spec = pl.AttackSpec(attack="step", variables=("temp_c",), onset=STEP_ONSET, magnitude=0.12, relative_to="range", length_days=90)
    attacked = pl.inject(series, spec).series.loc[demo.index]
    attacked.index.name = "date"
    attacked.reset_index().to_csv(TEST_DATA / "sensors" / "clay.csv", index=False, date_format="%Y-%m-%d", lineterminator="\n")
    size = float((attacked["temp_c"] - demo["temp_c"]).loc[STEP_ONSET])

    rain = pd.read_csv(SOURCE / "sensors" / "manhattan.csv", parse_dates=["date"]).set_index("date")
    rain.loc[COVER_START:COVER_END, "precip_mm"] = 0.0
    rain.reset_index().to_csv(TEST_DATA / "sensors" / "manhattan.csv", index=False, date_format="%Y-%m-%d", lineterminator="\n")
    return f"Clay +{size:.2f} C from {STEP_ONSET}; Manhattan gauge covered {COVER_START} to {COVER_END}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="no longer needed: the check has its own Compose project")
    parser.parse_args()
    warnings.filterwarnings("ignore")

    print(f"      {make_data()}", flush=True)
    try:
        compose("down", "-v")
        compose("up", "-d", "--wait", "base", env=ENV)
        compose("up", "-d", *[f"sensor-{s}" for s in SLUGS], env=ENV)
        reached = wait_for(lambda s: s["clock"]["day"] > CHECK_UNTIL and min(
            n["day"] for n in s["neighbours"].values()) >= CHECK_UNTIL, 60)
        check("The neighbour check follows the run", reached is not None)

        tables = {s: checks_of(s).loc[:CHECK_UNTIL] for s in SLUGS}
        clay = tables["clay"].loc[STEP_ONSET:]
        hit = clay[clay["status"] == "disagree"]
        first = hit.index.min() if len(hit) else None
        delay = (first - pd.Timestamp(STEP_ONSET)).days if first is not None else None
        check("The neighbours call out the hacked sensor", first is not None and hit["variable"].iloc[0] == "temperature",
              f"disagree on {hit['variable'].iloc[0] if len(hit) else '-'}, day {delay} of the attack")
        honest = {s: int((tables[s].loc[:CHECK_UNTIL, "status"] == "disagree").sum()) for s in SLUGS if s != "clay"}
        check("No honest station is called out", not any(honest.values()), f"days of 'disagree': {honest}")

        alarm = tables["manhattan"].loc[COVER_START:]
        alarm = alarm[alarm["rain_alarm"]]
        check("The covered rain gauge is caught", len(alarm) > 0,
              f"first alarm {alarm.index.min().date() if len(alarm) else '-'}, gauge covered from {COVER_START}")
        others = {s: int(tables[s]["rain_alarm"].sum()) for s in SLUGS if s != "manhattan"}
        check("No other station raises a rain alarm", not any(others.values()), f"{others}")

        s = state()
        bands = {slug: a["band"] for slug, a in s["assessments"].items()}
        votes = int(tables["rocky-ford"]["voters"].iloc[-1])
        check("A quarantined liar loses its vote", bands["clay"] != "quarantined" or votes == 3,
              f"Clay is {bands['clay']}, Rocky Ford now has {votes} voters")

        compose("stop", "sensor-manhattan", "sensor-rocky-ford", "sensor-ashland", env=ENV)
        day = state()["clock"]["day"]
        few = wait_for(lambda x: x if x["neighbours"]["rock-springs"]["day"] > day and
                       x["neighbours"]["rock-springs"]["status"] == "unavailable" else None, 15)
        check("With too few neighbours it says so, and gives no verdict", few is not None,
              f"Rock Springs has {few['neighbours']['rock-springs']['voters'] if few else '?'} voter")

        compose("stop", "sensor-rock-springs", "sensor-clay", env=ENV)
        wait_for(lambda x: not x["clock"]["running"] and x["scoring"]["waiting"] == 0, 15)
        time.sleep(0.6)
        before = state()
        compose("restart", "base", env=ENV)
        after = wait_for(lambda x: len(x["neighbours"]) == 5 and x, 90)
        same = after is not None and all(
            before["neighbours"][k]["status"] == after["neighbours"][k]["status"]
            and abs(before["neighbours"][k]["trust"] - after["neighbours"][k]["trust"]) < 1e-9 for k in SLUGS)
        check("A base-station restart keeps the neighbour verdicts", same)
    finally:
        compose("down", "-v")
        shutil.rmtree(TEST_DATA, ignore_errors=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"days_per_second": 4, "checks": results}, indent=2) + "\n", encoding="utf-8")
    failed = [r for r in results if not r["passed"]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
