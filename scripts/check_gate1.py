"""Gate 1 of the Phase 2 plan, on real containers: start = green, stop = gray, kill = gray, restart, forged heartbeat.

    python -m sensorguard.live.enrol        (once)
    docker compose up -d --build            (base station)
    docker compose --profile sensors build
    python scripts/check_gate1.py

Prints one line per check and writes results/live/gate1.json. It runs in its own Compose project on port 8091, so a
demo running on port 8090 is not touched.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
from check_isolation import CHECK_ENV, CHECK_URL

from sensorguard.live.contract import ALIVE, BY_SLUG, STATIONS
from sensorguard.live.sensor import SensorState, next_heartbeat
from sensorguard.trust.keys import FileSecureElement

ROOT = Path(__file__).resolve().parents[1]
URL = CHECK_URL
OUT = ROOT / "results" / "live" / "gate1.json"
SLUGS = [s.slug for s in STATIONS]
ENV = {**os.environ, **CHECK_ENV}
results: list[dict] = []


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", "--profile", "sensors", *args], cwd=ROOT, env=ENV, capture_output=True,
                          text=True, check=check)


def state() -> dict:
    return requests.get(f"{URL}/api/state", timeout=2).json()


def station(slug: str) -> dict:
    return next(s for s in state()["stations"] if s["station"] == slug)


def wait(slug: str, online: bool, start: float, timeout: float = 10.0) -> float | None:
    """Seconds from ``start`` until the station reaches the wanted state, or None."""
    while time.perf_counter() - start < timeout:
        if station(slug)["online"] is online:
            return time.perf_counter() - start
        time.sleep(0.02)
    return None


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def spread(values: list[float | None]) -> str:
    good = [v for v in values if v is not None]
    return f"{min(good):.2f} to {max(good):.2f} s" if good else "no value"


def replays() -> int:
    return state()["records"]["by_verdict"].get("reject:replay", 0)


def test_start() -> None:
    times = []
    for slug in SLUGS:
        compose("up", "-d", f"sensor-{slug}")
        times.append(wait(slug, True, time.perf_counter()))
    check("Each container turns green within about 1 s of running",
          all(t is not None and t <= 1.2 for t in times), spread(times))
    check("All five are online together", all(s["online"] for s in state()["stations"]))


def test_stop() -> None:
    times, reasons = [], []
    for slug in SLUGS:
        start = time.perf_counter()
        process = subprocess.Popen(["docker", "compose", "--profile", "sensors", "stop", f"sensor-{slug}"], cwd=ROOT, env=ENV,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        times.append(wait(slug, False, start))
        process.wait()
        reasons.append(station(slug)["reason"])
    check("docker compose stop turns gray at once, by a signed goodbye",
          all(t is not None and t <= 2.0 for t in times) and set(reasons) == {"goodbye"},
          f"{spread(times)} from the command")


def test_kill() -> None:
    compose("up", "-d", *[f"sensor-{s}" for s in SLUGS])
    for slug in SLUGS:
        wait(slug, True, time.perf_counter())
    time.sleep(1.5)
    times, reasons = [], []
    for slug in SLUGS:
        start = time.perf_counter()
        compose("kill", f"sensor-{slug}")
        times.append(wait(slug, False, start))
        reasons.append(station(slug)["reason"])
    check("docker kill turns gray within about 3 s, by silence",
          all(t is not None and t <= 4.0 for t in times) and set(reasons) == {"silence"}, spread(times))


def test_restart() -> None:
    before = replays()
    compose("up", "-d", *[f"sensor-{s}" for s in SLUGS])
    times = [wait(slug, True, time.perf_counter()) for slug in SLUGS]
    time.sleep(2.5)
    still = all(s["online"] for s in state()["stations"])
    check("Restart works with no replay rejection", all(t is not None for t in times) and still and replays() == before,
          f"new replay rejections: {replays() - before}")


def test_forged() -> None:
    compose("stop", "sensor-clay")
    wait("clay", False, time.perf_counter())
    with tempfile.TemporaryDirectory() as folder:
        fake = SensorState(Path(folder) / "fake.json")
        fake.heartbeat.next_seq = 10_000_000
        raw = next_heartbeat(FileSecureElement.generate(), BY_SLUG["clay"].id, fake, ALIVE, int(time.time()))
    reply = requests.post(f"{URL}/ingest", data=raw, timeout=2)
    time.sleep(0.5)
    check("A forged heartbeat does not turn a station green",
          reply.status_code == 403 and reply.json()["reason"] == "forged" and not station("clay")["online"],
          f"HTTP {reply.status_code}, {reply.json()['reason']}")
    compose("up", "-d", "sensor-clay")
    check("The honest sensor still comes back after the forgery", wait("clay", True, time.perf_counter()) is not None)


def inside(service: str, command: str) -> subprocess.CompletedProcess:
    return compose("exec", "-T", service, "sh", "-c", command, check=False)


def test_isolation() -> None:
    base_keys = inside("base", "ls -A /keys").stdout.split()
    check("The base station holds only the public trust file", base_keys == ["trust.json"], ", ".join(base_keys))
    secrets = inside("sensor-clay", "ls -A /run/secrets").stdout.split()
    check("A sensor holds only its own key", secrets == ["station_key"], ", ".join(secrets))
    check("A sensor has no base-station code", inside("sensor-clay", "test ! -e /app/sensorguard/live/base.py").returncode == 0)
    check("Containers do not run as root",
          inside("sensor-clay", "id -u").stdout.strip() == "10001" and inside("base", "id -u").stdout.strip() == "10001")
    check("A sensor's program files are read-only", inside("sensor-clay", "touch /app/x").returncode != 0)
    for image in ("sensorguard/sensor:dev", "sensorguard/base:dev"):
        found = subprocess.run(["docker", "run", "--rm", "--entrypoint", "sh", image, "-c",
                                "find /app /state /keys /run/secrets -name '*.key' 2>/dev/null"],
                               capture_output=True, text=True).stdout.split()
        check(f"No key is baked into {image}", not found)


def main() -> int:
    compose("down", "-v")
    compose("up", "-d", "--wait", "base")
    compose("stop", *[f"sensor-{s}" for s in SLUGS])
    for slug in SLUGS:
        wait(slug, False, time.perf_counter())
    check("Start: all stations gray", not any(s["online"] for s in state()["stations"]))
    test_start()
    test_stop()
    test_kill()
    test_restart()
    test_forged()
    test_isolation()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"checks": results}, indent=2) + "\n", encoding="utf-8")
    compose("down", "-v")
    failed = [r for r in results if not r["passed"]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
