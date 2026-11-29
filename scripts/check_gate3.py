"""Gate 3 of the Phase 2 plan: the full demo, three times in a row, at real demo speed (1 simulated day per second).

    python scripts/check_gate3.py

Each run: man in the middle on Rocky Ford, hacked sensor on Clay until the farm decision differs, server break-in on
Ashland Bottoms, then Reset.  It uses its own Compose project on ports 8091 and 8093, so a demo on port 8090 is not
touched.  Writes results/live/gate3.json.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests
from check_isolation import CHECK_ATTACKER_URL, CHECK_ENV, CHECK_URL

from sensorguard.live.contract import STATIONS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "live" / "gate3.json"
ENV = {"DAYS_PER_SECOND": "1"}
SLUGS = [s.slug for s in STATIONS]
AUTH = ("attacker", (ROOT / "live" / "keys" / "control" / "attacker.password").read_text(encoding="utf-8").strip())
DEMO_LIMIT_S = 120.0
RUNS = 3
results: list[dict] = []


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", "--profile", "sensors", *args], cwd=ROOT,
                          env={**os.environ, **CHECK_ENV, **ENV}, capture_output=True, text=True, check=check)


def state() -> dict:
    return requests.get(f"{CHECK_URL}/api/state", timeout=5).json()


def post(path: str, body: dict | None = None) -> requests.Response:
    reply = requests.post(f"{CHECK_ATTACKER_URL}{path}", json=body or {}, auth=AUTH, timeout=40)
    reply.raise_for_status()
    return reply


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def wait_for(condition, timeout: float, every: float = 0.05):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            value = condition()
        except (requests.RequestException, ValueError, KeyError):
            value = None
        if value:
            return value
        time.sleep(every)
    return None


def colors() -> dict[str, str]:
    return {s["station"]: s.get("band") or "none" for s in state()["stations"]}


def others_green(target: str) -> bool:
    return all(band == "trusted" for slug, band in colors().items() if slug != target)


def farm_differs() -> dict | None:
    days = requests.get(f"{CHECK_URL}/api/farm/clay", timeout=10).json()["days"]
    for row in days:
        if row["level_without"] is not None and row["level_with"] is not None and row["level_without"] != row["level_with"]:
            return row
    return None


def one_demo(number: int) -> dict:
    started = time.monotonic()
    out: dict = {"run": number}

    # 1. Man in the middle
    wait_for(lambda: state()["clock"]["day"] >= "2024-06-20", 15)
    post("/api/launch", {"preset": "link-change", "target": "rocky-ford"})
    caught = wait_for(lambda: state()["links"].get("rocky-ford", {}).get("reason") == "forged", 6)
    time.sleep(1.5)
    out["p2"] = bool(caught) and colors()["rocky-ford"] == "trusted" and others_green("rocky-ford")
    post("/api/stop")

    # 2. Hacked sensor, until SensorGuard changes the farm decision
    wait_for(lambda: state()["clock"]["day"] >= "2024-07-01", 25)
    post("/api/launch", {"preset": "sensor-step", "target": "clay"})
    red = wait_for(lambda: colors()["clay"] == "quarantined", 25)
    out["p1"] = bool(red)
    differs = wait_for(farm_differs, 30, every=0.4)
    out["farm"] = differs["day"] if differs else None
    out["farm_levels"] = (differs["level_without"], differs["level_with"]) if differs else None
    out["only_target"] = others_green("clay")
    post("/api/stop")

    # 3. Server intruder
    post("/api/launch", {"preset": "server-rewrite", "target": "ashland"})
    broken = wait_for(lambda: (lambda l: l if not l["ok"] else None)(state()["ledger"]), 8)
    out["p3"] = bool(broken) and broken["station"] == "ashland"
    out["seconds"] = round(time.monotonic() - started, 1)
    post("/api/stop")

    # 4. Reset
    out["reset_seconds"] = float(post("/api/reset").json()["seconds"])
    clean = wait_for(lambda: (lambda s: s if s["ledger"]["ok"] and s["records"]["rejected"] == 0
                              and all(b in ("trusted", "none") for b in (a["band"] for a in s["assessments"].values())) else None)(state()), 8)
    out["reset_ok"] = clean is not None
    return out


def main() -> int:
    runs: list[dict] = []
    try:
        print("building images", flush=True)
        compose("build")
        compose("down", "-v")
        compose("up", "-d", "--wait", "base", "link-proxy", "attacker", "intruder")
        compose("up", "-d", *[f"sensor-{s}" for s in SLUGS])
        online = wait_for(lambda: sum(s["online"] for s in state()["stations"]) == 5, 20)
        check("All five sensors are online", bool(online))
        post("/api/reset")
        for number in range(1, RUNS + 1):
            out = one_demo(number)
            runs.append(out)
            print(f"      run {number}: {json.dumps(out)}", flush=True)
        for label, key in (("Man in the middle caught, station stays green", "p2"), ("Hacked sensor quarantined", "p1"),
                           ("Only the hacked station changed color", "only_target"), ("Server break-in named", "p3"),
                           ("Reset returns to a clean state", "reset_ok")):
            check(f"{label}, {RUNS} of {RUNS}", all(r[key] for r in runs), f"{sum(bool(r[key]) for r in runs)} of {RUNS}")
        check(f"The farm decision differs with SensorGuard, {RUNS} of {RUNS}", all(r["farm"] for r in runs),
              ", ".join(str(r["farm"]) for r in runs))
        check(f"Each demo fits in {DEMO_LIMIT_S:.0f} s", all(r["seconds"] <= DEMO_LIMIT_S for r in runs),
              ", ".join(f"{r['seconds']} s" for r in runs))
        check("Reset under 10 s", all(r["reset_seconds"] < 10 for r in runs), ", ".join(f"{r['reset_seconds']} s" for r in runs))
    finally:
        compose("down", "-v", check=False)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"days_per_second": 1, "runs": runs, "checks": results}, indent=2) + "\n", encoding="utf-8")
    failed = [r for r in results if not r["passed"]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
