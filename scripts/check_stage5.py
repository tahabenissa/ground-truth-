"""Stage 5 of the Phase 2 plan, on real containers: every attack preset, launched from the attacker page.

    python scripts/check_stage5.py

Each preset is rehearsed 5 times, on 5 different start days, with a full Reset before each one.  A clean run comes
first: a signal that also appears in the clean run on the same day does not count as a catch.

It uses its own Compose project on ports 8091 and 8093, so a demo running on port 8090 is not touched.
Writes results/live/stage5.json.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests
from check_isolation import CHECK_ATTACKER_URL, CHECK_ENV, CHECK_URL

from sensorguard.live.attacks import PRESETS
from sensorguard.live.contract import DEMO_START, STATIONS, VARIABLES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "live" / "stage5.json"
ENV = {"DAYS_PER_SECOND": "4"}
SLUGS = [s.slug for s in STATIONS]
AUTH = ("attacker", (ROOT / "live" / "keys" / "control" / "attacker.password").read_text(encoding="utf-8").strip())
LAUNCH_DAYS = ("2024-07-01", "2024-07-03", "2024-07-05", "2024-07-07", "2024-07-09")     # the day before each onset
WATCH_DAYS = {"sensor-step": 30, "sensor-drift": 45, "sensor-replay": 8}
CLEAN_UNTIL = "2024-08-31"
RESET_LIMIT_S = 10.0
results: list[dict] = []


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", "--profile", "sensors", *args], cwd=ROOT,
                          env={**os.environ, **CHECK_ENV, **ENV}, capture_output=True, text=True, check=check)


def fails_inside(service: str, *command: str) -> bool:
    return compose("exec", "-T", service, *command, check=False).returncode != 0


def state() -> dict:
    return requests.get(f"{CHECK_URL}/api/state", timeout=5).json()


def clock_day() -> str:
    return requests.get(f"{CHECK_URL}/clock", timeout=5).json()["day"]


def post(path: str, body: dict | None = None) -> requests.Response:
    return requests.post(f"{CHECK_ATTACKER_URL}{path}", json=body or {}, auth=AUTH, timeout=40)


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def wait_for(condition, timeout: float, every: float = 0.03):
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


def plus(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def station_of(status: dict, slug: str) -> dict:
    return next(s for s in status["stations"] if s["station"] == slug)


def reset() -> float:
    reply = post("/api/reset")
    reply.raise_for_status()
    return float(reply.json()["seconds"])


def wait_until_scored(day: str, slug: str) -> None:
    wait_for(lambda: clock_day() > day and state()["scoring"]["waiting"] == 0
             and state()["neighbours"].get(slug, {}).get("day", "") >= day, 40)


def signals(slug: str, first: str, last: str) -> dict[str, set[str]]:
    trust = requests.get(f"{CHECK_URL}/api/trust/{slug}", timeout=10).json()["days"]
    near = requests.get(f"{CHECK_URL}/api/neighbours/{slug}", timeout=10).json()["days"]
    inside = lambda row: first <= row["day"] <= last
    return {"band": {r["day"] for r in trust if inside(r) and r["band"] != "trusted"},
            "alarm": {r["day"] for r in trust if inside(r) and r["alarm"]},
            "neighbours": {r["day"] for r in near if inside(r) and r["status"] == "disagree"}}


def truth_of(slug: str) -> dict[str, list[float]]:
    frame = pd.read_csv(ROOT / "live" / "data" / "sensors" / f"{slug}.csv").set_index("date")[list(VARIABLES)]
    return {day: list(values) for day, values in zip(frame.index, frame.to_numpy())}


def stored_values_are_true(slug: str, truth: dict) -> bool:
    rows = requests.get(f"{CHECK_URL}/api/readings/{slug}", timeout=10).json()["readings"]
    for row in rows:
        for name, expected in zip(VARIABLES, truth[row["day"]]):
            got = row["values"][name]
            if got is None or pd.isna(expected):
                if not (got is None and pd.isna(expected)):
                    return False
            elif abs(got - expected) > 0.0011:
                return False
    return bool(rows)


def launch_on(preset_id: str, day: str) -> dict:
    wait_for(lambda: clock_day() >= day, 30, every=0.01)
    reply = post("/api/launch", {"preset": preset_id})
    reply.raise_for_status()
    return reply.json()["active"]


def rehearse_link(preset: dict, day: str, truth: dict) -> tuple[bool, str]:
    slug, expected = preset["target"], {"link-change": "forged", "link-resend": "replay"}[preset["id"]]
    launch_on(preset["id"], day)
    alert = wait_for(lambda: state()["links"].get(slug, {}).get("reason") == expected, 10)
    time.sleep(1.0)
    status = state()
    clean = stored_values_are_true(slug, truth)
    online = station_of(status, slug)["online"]
    post("/api/stop")
    return bool(alert and clean and online), f"alert={expected if alert else 'none'}, stored data true={clean}, stayed online={online}"


def rehearse_block(preset: dict, day: str) -> tuple[bool, str]:
    slug = preset["target"]
    launch_on(preset["id"], day)
    gray = wait_for(lambda: not station_of(state(), slug)["online"], 8)
    running = compose("ps", "--status", "running", "-q", f"sensor-{slug}").stdout.strip() != ""
    time.sleep(1.0)
    post("/api/stop")
    gap = wait_for(lambda: state()["links"].get(slug, {}).get("reason") == "gap", 8)
    back = wait_for(lambda: station_of(state(), slug)["online"], 8)
    return bool(gray and running and gap and back), f"gray while running={bool(gray and running)}, gap on release={bool(gap)}, back={bool(back)}"


def rehearse_sensor(preset: dict, day: str, clean: dict) -> tuple[bool, str]:
    slug = preset["target"]
    active = launch_on(preset["id"], day)
    onset, last = active["onset"], plus(active["onset"], WATCH_DAYS[preset["id"]] - 1)
    wait_until_scored(last, slug)
    seen = signals(slug, onset, last)
    new = {name: sorted(days - clean[slug][name]) for name, days in seen.items()}
    visible = new["band"] or new["neighbours"]
    hit = visible if preset["id"] != "sensor-replay" else (visible or new["alarm"])
    ledger_ok = state()["ledger"]["ok"]
    post("/api/stop")
    delay = (date.fromisoformat(min(hit)) - date.fromisoformat(onset)).days + 1 if hit else None
    firsts = {k: (v[0] if v else "-") for k, v in new.items()}
    return bool(hit and ledger_ok), f"onset {onset}, caught on day {delay}, first band {firsts['band']}, neighbours {firsts['neighbours']}, alarm {firsts['alarm']}"


def rehearse_server(preset: dict, day: str) -> tuple[bool, str]:
    slug = preset["target"]
    launch_on(preset["id"], day)
    broken = wait_for(lambda: (lambda l: l if not l["ok"] else None)(state()["ledger"]), 10)
    post("/api/stop")
    named = bool(broken) and broken["station"] == slug
    return named, f"ledger names {broken['station']}, {broken['day']}, entry {broken['first_broken']}" if broken else "ledger not broken"


def isolation_checks() -> None:
    check("The detector cannot read the truth log", fails_inside("base", "ls", "/truth"))
    check("A sensor cannot write attack commands", fails_inside("sensor-clay", "touch", "/control/x"))
    check("The link proxy cannot write attack commands", fails_inside("link-proxy", "touch", "/control/x"))
    check("A sensor cannot reach the base station directly",
          fails_inside("sensor-clay", "python", "-c", "import socket; socket.gethostbyname('base')"))
    container = compose("ps", "-q", "intruder").stdout.strip()
    mode = subprocess.run(["docker", "inspect", "-f", "{{.HostConfig.NetworkMode}}", container],
                          capture_output=True, text=True, check=True).stdout.strip()
    check("The intruder has no network", mode == "none", mode)
    where = compose("port", "attacker", "8000").stdout.strip()
    check("The attacker page is local only", where.startswith("127.0.0.1:"), where)
    check("The attacker page needs its password", requests.get(CHECK_ATTACKER_URL, timeout=5).status_code == 401)
    check("Reset needs the private token", requests.post(f"{CHECK_URL}/control/reset", timeout=5).status_code == 404)


def main() -> int:
    trials: list[dict] = []
    reset_seconds: list[float] = []
    truths = {p["target"]: truth_of(p["target"]) for p in PRESETS}
    try:
        print("building images", flush=True)
        compose("build")
        compose("down", "-v")
        compose("up", "-d", "--wait", "base", "link-proxy", "attacker", "intruder")
        compose("up", "-d", *[f"sensor-{s}" for s in SLUGS])
        online = wait_for(lambda: sum(s["online"] for s in state()["stations"]) == 5, 20)
        check("All five sensors are online through the link proxy", bool(online))
        isolation_checks()

        reset_seconds.append(reset())
        wait_until_scored(CLEAN_UNTIL, "clay")
        wait_until_scored(CLEAN_UNTIL, "manhattan")
        clean = {slug: signals(slug, DEMO_START, CLEAN_UNTIL) for slug in ("clay", "manhattan")}
        print("      clean run: " + json.dumps({k: {n: len(d) for n, d in v.items()} for k, v in clean.items()}), flush=True)
        check("Clean run: the attacked stations stay green with neighbours agreeing",
              not any(clean[s]["band"] or clean[s]["neighbours"] for s in clean))

        for preset in PRESETS:
            caught = 0
            for day in LAUNCH_DAYS:
                reset_seconds.append(reset())
                after = wait_for(lambda: (lambda s: s if s["ledger"]["ok"] and s["records"]["rejected"] == 0 else None)(state()), 5)
                if preset["action"] in ("change", "resend"):
                    passed, detail = rehearse_link(preset, day, truths[preset["target"]])
                elif preset["action"] == "block":
                    passed, detail = rehearse_block(preset, day)
                elif preset["position"] == "P1":
                    passed, detail = rehearse_sensor(preset, day, clean)
                else:
                    passed, detail = rehearse_server(preset, day)
                passed = passed and after is not None
                caught += passed
                trials.append({"preset": preset["id"], "launch_day": day, "caught": bool(passed), "detail": detail})
                print(f"      {preset['id']:15} {day} {'caught' if passed else 'MISSED'}  {detail}", flush=True)
            check(f"Preset {preset['id']} is caught 5 of 5", caught == 5, f"{caught} of 5")

        check(f"Reset takes under {RESET_LIMIT_S:.0f} s", max(reset_seconds) < RESET_LIMIT_S,
              f"slowest {max(reset_seconds):.2f} s over {len(reset_seconds)} resets")
        entries = requests.get(f"{CHECK_ATTACKER_URL}/api/truth", auth=AUTH, timeout=10).json()["entries"]
        launched = sum(e["event"] == "launch" for e in entries)
        check("Every launch is in the truth log", launched == len(trials), f"{launched} launches, {len(trials)} rehearsals")
    finally:
        logs = compose("logs", "--tail", "15", "base", "link-proxy", "intruder", check=False).stdout
        (ROOT / "results" / "live").mkdir(parents=True, exist_ok=True)
        OUT.with_suffix(".log").write_text(logs, encoding="utf-8")
        compose("down", "-v", check=False)

    OUT.write_text(json.dumps({"days_per_second": 4, "reset_seconds": reset_seconds, "checks": results, "trials": trials},
                              indent=2) + "\n", encoding="utf-8")
    failed = [r for r in results if not r["passed"]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
