"""Stage 2 of the Phase 2 plan, on real containers: clock, signed readings, SQLite, ledger, warm start.

    python scripts/check_stage2.py

It runs in its own Compose project on port 8091, so a demo running on port 8090 is not touched.
Writes results/live/stage2.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests
from check_isolation import CHECK_ENV, CHECK_URL

from sensorguard.live.contract import DEMO_END, DEMO_START, STATIONS, VARIABLES

ROOT = Path(__file__).resolve().parents[1]
URL = CHECK_URL
OUT = ROOT / "results" / "live" / "stage2.json"
SLUGS = [s.slug for s in STATIONS]
SPEED = 5
results: list[dict] = []


def compose(*args: str, speed: int = SPEED, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, **CHECK_ENV, "DAYS_PER_SECOND": str(speed)}
    return subprocess.run(["docker", "compose", "--profile", "sensors", *args], cwd=ROOT, env=env, capture_output=True,
                          text=True, check=check)


def state() -> dict:
    return requests.get(f"{URL}/api/state", timeout=3).json()


def wait_for(condition, timeout: float, every: float = 0.05):
    """The first truthy value of condition(state), or None after the timeout."""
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


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def source(slug: str) -> dict[str, list[float | None]]:
    with (ROOT / "live" / "data" / "sensors" / f"{slug}.csv").open(newline="", encoding="utf-8") as file:
        return {r["date"]: [float(r[v]) if r[v] != "" else None for v in VARIABLES] for r in csv.DictReader(file)}


def stored(slug: str) -> list[dict]:
    return requests.get(f"{URL}/api/readings/{slug}", timeout=5).json()["readings"]


def after(days: int) -> str:
    return (date.fromisoformat(DEMO_START) + timedelta(days=days)).isoformat()


def holes(days: list[str]) -> str:
    """Missing days as compact ranges."""
    ranges: list[list[str]] = []
    for day in days:
        if ranges and date.fromisoformat(day) - date.fromisoformat(ranges[-1][1]) == timedelta(days=1):
            ranges[-1][1] = day
        else:
            ranges.append([day, day])
    return ", ".join(f"{a} to {b}" if a != b else a for a, b in ranges) or "none"


def day_at_least(day: str):
    return lambda s: s["clock"]["day"] >= day


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="no longer needed: the check has its own Compose project")
    parser.parse_args()

    compose("down", "-v")
    compose("up", "-d", "--wait", "base")
    s = state()
    check("Warm start: 1,261 clean days per station are loaded", s["history_days"] == 1261 * len(SLUGS),
          f"{s['history_days']} station-days")
    time.sleep(1.5)
    s = state()
    check("The clock waits on the first day while no sensor is online",
          s["clock"]["day"] == DEMO_START and not s["clock"]["running"], s["clock"]["day"])

    compose("up", "-d", *[f"sensor-{slug}" for slug in SLUGS])
    check("The clock starts when sensors come online",
          wait_for(lambda x: x["clock"]["running"] and x["clock"]["day"] > DEMO_START, 8) is not None)

    wait_for(day_at_least(after(25)), 15)
    start = time.perf_counter()
    day_before = state()["clock"]["day"]
    compose("stop", "sensor-clay")
    stopped_day = state()["clock"]["day"]
    wait_for(day_at_least(after(45)), 15)
    resumed_day = state()["clock"]["day"]
    compose("up", "-d", "sensor-clay")
    wait_for(lambda x: next(i for i in x["stations"] if i["station"] == "clay")["online"], 5)
    gap = [r["day"] for r in stored("clay") if stopped_day < r["day"] < resumed_day]
    check("A stopped sensor sends nothing, and no value is invented for it", not gap,
          f"stopped {stopped_day} to {resumed_day} after {time.perf_counter() - start:.1f} s, stored days inside: {len(gap)}")

    wait_for(day_at_least(after(70)), 15)
    before_restart = state()
    compose("restart", "base")
    after_restart = wait_for(lambda x: x if x["clock"]["running"] else None, 40)
    check("A base-station restart keeps the day, the counters and the ledger",
          after_restart["clock"]["day"] >= before_restart["clock"]["day"]
          and after_restart["records"]["accepted"] >= before_restart["records"]["accepted"]
          and after_restart["ledger"]["ok"] and after_restart["ledger"]["entries"] >= before_restart["ledger"]["entries"],
          f"day {before_restart['clock']['day']} -> {after_restart['clock']['day']}, "
          f"ledger {before_restart['ledger']['entries']} -> {after_restart['ledger']['entries']}")

    check("The run reaches its last day", wait_for(lambda x: x["clock"]["finished"], 90) is not None, DEMO_END)
    time.sleep(1.0)

    total, wrong, missing = 0, 0, {}
    for slug in SLUGS:
        truth, rows = source(slug), stored(slug)
        total += len(rows)
        wrong += sum(1 for r in rows if [r["values"][v] for v in VARIABLES] != truth[r["day"]])
        missing[slug] = len(truth) - len(rows)
        have = {r["day"] for r in rows}
        print(f"      {slug} missing days: {holes(sorted(set(truth) - have))}", flush=True)
    check("Every stored value equals the station's source file exactly", total > 0 and wrong == 0,
          f"{total} readings compared, {wrong} different")
    others = [missing[slug] for slug in SLUGS if slug != "clay"]
    check("Only Clay has a real hole in its data", missing["clay"] >= 15 and max(others) <= 6,
          f"days missing: {missing}")

    verdicts = state()["records"]["by_verdict"]
    bad = {k: n for k, n in verdicts.items() if k.startswith("reject:") and k != "reject:replay"}
    check("No honest record was rejected", not bad, f"replays after a lost reply: {verdicts.get('reject:replay', 0)}, other: {bad}")
    time.sleep(3.3)
    s = state()
    check("Ledger is intact and holds every reading", s["ledger"]["ok"] and s["ledger"]["entries"] == total,
          f"{s['ledger']['entries']} entries, full check {s['ledger']['checked_ms']} ms")

    base_days = compose("exec", "-T", "base", "sh", "-c",
                        "cat /history/*.csv | cut -d, -f1 | grep -v date | sort | tail -1").stdout.strip()
    check("The base station cannot read a demo day in advance", base_days < DEMO_START, f"latest history day {base_days}")
    files = compose("exec", "-T", "sensor-clay", "ls", "-A", "/data").stdout.split()
    first_day = compose("exec", "-T", "sensor-clay", "sh", "-c",
                        "cut -d, -f1 /data/station.csv | grep -v date | sort | head -1").stdout.strip()
    write = compose("exec", "-T", "sensor-clay", "sh", "-c", "echo x >> /data/station.csv", check=False)
    check("A sensor sees only its own demo file, read-only",
          files == ["station.csv"] and first_day == DEMO_START and write.returncode != 0, f"{files}, first day {first_day}")

    target = after(100)
    edit = ("import sqlite3; c = sqlite3.connect('/data/base.sqlite'); "
            f"n = c.execute(\"UPDATE readings SET temp_c = temp_c + 5 WHERE station_id = 3 AND day = '{target}'\").rowcount; "
            "c.commit(); print(n)")
    changed = compose("exec", "-T", "base", "python", "-c", edit).stdout.strip()
    start = time.perf_counter()
    found = wait_for(lambda x: x["ledger"] if not x["ledger"]["ok"] else None, 6)
    check("An intruder who rewrites a stored value is found by the ledger",
          changed == "1" and found is not None and found["station"] == "ashland" and found["day"] == target
          and found["reason"] == "reading_changed",
          f"found in {time.perf_counter() - start:.1f} s at entry {found and found['first_broken']}, {found and found['day']}")

    compose("restart", "base")
    wait_for(lambda x: True, 15)
    s = state()
    check("The break is still reported after a restart", not s["ledger"]["ok"], str(s["ledger"]["reason"]))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"days_per_second": SPEED, "checks": results}, indent=2) + "\n", encoding="utf-8")
    compose("down", "-v", speed=1)
    failed = [r for r in results if not r["passed"]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
