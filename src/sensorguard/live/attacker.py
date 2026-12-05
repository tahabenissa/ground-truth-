"""The private attacker page.  Only rehearsed presets can be launched.

It is published on 127.0.0.1 only and protected by a password.  Each launch is written to a truth log in its own
volume: the detectors never receive it, so the results can be compared with the truth afterwards.

    uvicorn --factory sensorguard.live.attacker:create_app --port 8000

Settings (environment): BASE_URL, CONTROL_DIR, TRUTH_FILE, SCALES_FILE, CONTROL_TOKEN_FILE, PASSWORD_FILE.
"""

from __future__ import annotations

import base64
import binascii
import hmac
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .attacks import INTRUDER_FILE, LINK_FILE, POWER_FILE, PRESET_BY_ID, PRESETS, CommandFile, sensor_file, write_command
from .contract import BY_SLUG, DEMO_START, STATIONS

STATIC = Path(__file__).with_name("static_attacker")
USERNAME = "attacker"
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _read(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8").strip()


class Controller:
    def __init__(self, base_url: str, control_dir: str | Path, truth_file: str | Path, scales: dict, token: str):
        self.base_url, self.control_dir, self.truth_file, self.scales, self.token = \
            base_url.rstrip("/"), Path(control_dir), Path(truth_file), scales, token
        self.active: dict | None = None
        self._lock = threading.Lock()
        saved = CommandFile(self.control_dir / POWER_FILE).current() or {}
        self.power_off: set[str] = {s for s in saved.get("off") or [] if s in BY_SLUG}

    def clock(self) -> dict:
        with urllib.request.urlopen(f"{self.base_url}/clock", timeout=3) as reply:
            return json.load(reply)

    def _log(self, entry: dict) -> None:
        with self.truth_file.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"at": time.time(), **entry}) + "\n")

    def _clear(self) -> None:
        stamp = time.time_ns()
        for station in STATIONS:
            write_command(self.control_dir, sensor_file(station.slug), {"id": stamp, "action": "none"})
        write_command(self.control_dir, LINK_FILE, {"id": stamp, "action": "none"})
        write_command(self.control_dir, INTRUDER_FILE, {"id": stamp, "action": "none"})

    def power(self, slug: str, on: bool) -> list[str]:
        """Switch one sensor on or off.  It is a demo control, not an attack, so Stop does not change it."""
        if slug not in BY_SLUG:
            raise KeyError("unknown sensor")
        with self._lock:
            (self.power_off.discard if on else self.power_off.add)(slug)
            write_command(self.control_dir, POWER_FILE, {"id": time.time_ns(), "off": sorted(self.power_off)})
            self._log({"event": "switch on" if on else "switch off", "target": slug})
            return sorted(self.power_off)

    def read(self, path: str) -> dict:
        with urllib.request.urlopen(f"{self.base_url}{path}", timeout=3) as reply:
            return json.load(reply)

    def stage(self, slug: str, after_curves: str, after_farm: str) -> dict:
        """What the defenders see, for the stage screen.  Only public base-station data."""
        if slug not in BY_SLUG:
            raise KeyError("unknown sensor")
        state = self.read("/api/state")
        keep = ("run", "clock", "stations", "ledger", "records", "links", "assessments", "neighbours", "events", "heartbeats")
        return {"active": self.active, "power_off": sorted(self.power_off), "state": {key: state.get(key) for key in keep},
                "curves": self.read(f"/api/curves/{slug}?after={after_curves}"),
                "farm": self.read(f"/api/farm/{slug}?after={after_farm}")}

    def live(self) -> dict:
        """What the base station shows for each sensor, for the sensor picker."""
        with urllib.request.urlopen(f"{self.base_url}/api/state", timeout=3) as reply:
            state = json.load(reply)
        return {s["station"]: {"online": s["online"], "band": s.get("band"), "trust": s.get("trust")}
                for s in state["stations"]}

    def launch(self, preset_id: str, target: str | None = None) -> dict:
        """Launch a preset on the chosen sensor.  Without a choice, on the sensor it was rehearsed on."""
        preset = PRESET_BY_ID.get(preset_id)
        if preset is None:
            raise KeyError("unknown preset")
        rehearsed = preset["target"]
        target = target or rehearsed
        if target not in BY_SLUG:
            raise KeyError("unknown sensor")
        preset = {**preset, "target": target}
        with self._lock:
            clock = self.clock()
            onset = (date.fromisoformat(clock["day"]) + timedelta(days=1)).isoformat()
            command = {**{k: v for k, v in preset.items() if k not in ("title", "detail", "expect")},
                       "id": time.time_ns(), "sensor_id": BY_SLUG[preset["target"]].id, "onset": onset}
            if preset["action"] == "replay":
                earliest = date.fromisoformat(DEMO_START) + timedelta(days=preset["source_offset_days"])
                if date.fromisoformat(onset) < earliest:
                    raise ValueError(f"wait until {earliest}: the sensor has no earlier week to copy yet")
            if preset.get("relative_to") in ("range", "std"):
                command["base"] = self.scales[preset["target"]][preset["variable"]][preset["relative_to"]]
            self._clear()
            name = {"P1": sensor_file(preset["target"]), "P2": LINK_FILE, "P3": INTRUDER_FILE}[preset["position"]]
            write_command(self.control_dir, name, command)
            self.active = {"preset": preset_id, "title": preset["title"], "target": target,
                           "position": preset["position"], "onset": onset, "rehearsed": target == rehearsed}
            self._log({"event": "launch", "run": clock.get("run"), "clock_day": clock["day"], **self.active})
            return self.active

    def stop(self) -> None:
        with self._lock:
            self._clear()
            if self.active:
                self._log({"event": "stop", **self.active})
            self.active = None

    def reset(self) -> dict:
        self.stop()
        for slug in list(self.power_off):       # a reset starts with every sensor switched on
            self.power(slug, True)
        request = urllib.request.Request(f"{self.base_url}/control/reset", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json", "X-Control-Token": self.token})
        with urllib.request.urlopen(request, timeout=30) as reply:
            result = json.load(reply)
        self._log({"event": "reset", "run": result.get("run")})
        return result

    def pause(self, paused: bool) -> dict:
        request = urllib.request.Request(f"{self.base_url}/control/pause", data=json.dumps({"paused": paused}).encode(),
                                         method="POST",
                                         headers={"Content-Type": "application/json", "X-Control-Token": self.token})
        with urllib.request.urlopen(request, timeout=5) as reply:
            result = json.load(reply)
        self._log({"event": "pause" if result.get("paused") else "resume", "clock_day": result.get("day")})
        return result

    def truth(self) -> list[dict]:
        if not self.truth_file.exists():
            return []
        return [json.loads(line) for line in self.truth_file.read_text(encoding="utf-8").splitlines() if line]


def _authorised(header: str | None, password: str) -> bool:
    if not header or not header.startswith("Basic "):
        return False
    try:
        user, _, given = base64.b64decode(header[6:]).decode("utf-8").partition(":")
    except (binascii.Error, UnicodeDecodeError):
        return False
    return hmac.compare_digest(user.encode(), USERNAME.encode()) and hmac.compare_digest(given.encode(), password.encode())


def create_app(controller: Controller | None = None, password: str | None = None) -> FastAPI:
    if controller is None:
        scales = json.loads(_read(os.environ.get("SCALES_FILE", "/scales/attack_scales.json")))
        controller = Controller(os.environ.get("BASE_URL", "http://base:8000"), os.environ.get("CONTROL_DIR", "/control"),
                                os.environ.get("TRUTH_FILE", "/truth/truth.jsonl"), scales,
                                _read(os.environ.get("CONTROL_TOKEN_FILE", "/run/secrets/control_token")))
    password = password if password is not None else _read(os.environ.get("PASSWORD_FILE", "/run/secrets/attacker_password"))
    app = FastAPI(title="SensorGuard attacker", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if not _authorised(request.headers.get("authorization"), password):
            return Response("Password required", status_code=401, headers={"WWW-Authenticate": 'Basic realm="attacker"'})
        if request.method == "POST":
            # A page on another site cannot use the browser's saved password to launch an attack.
            same_site = request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")
            is_json = request.headers.get("content-type", "").split(";")[0].strip() == "application/json"
            if not same_site or not is_json:
                return JSONResponse({"error": "refused"}, status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/status")
    def status():
        try:
            clock = controller.clock()
        except (OSError, TimeoutError, ValueError):
            clock = None
        try:
            live = controller.live()
        except (OSError, TimeoutError, ValueError, KeyError):
            live = {}
        presets = [{k: p.get(k) for k in ("id", "position", "target", "title", "detail", "expect")} for p in PRESETS]
        names = {s.slug: s.name for s in STATIONS}
        return {"clock": clock, "active": controller.active, "presets": presets, "stations": names, "live": live,
                "power_off": sorted(controller.power_off)}

    @app.post("/api/launch")
    def launch(body: dict):
        try:
            target = body.get("target")
            return {"active": controller.launch(str(body.get("preset")), str(target) if target else None)}
        except KeyError as error:
            return JSONResponse({"error": str(error.args[0]) if error.args else "unknown"}, status_code=404)
        except ValueError as error:
            return JSONResponse({"error": str(error)}, status_code=409)
        except (OSError, TimeoutError):
            return JSONResponse({"error": "the base station cannot be reached"}, status_code=502)

    @app.post("/api/stop")
    def stop():
        controller.stop()
        return {"active": None}

    @app.post("/api/power")
    def power(body: dict):
        try:
            return {"power_off": controller.power(str(body.get("station")), bool(body.get("on", True)))}
        except KeyError:
            return JSONResponse({"error": "unknown sensor"}, status_code=404)

    @app.post("/api/pause")
    def pause(body: dict):
        try:
            return controller.pause(bool(body.get("paused", True)))
        except (OSError, TimeoutError, ValueError):
            return JSONResponse({"error": "the base station cannot be reached"}, status_code=502)

    @app.post("/api/reset")
    def reset():
        try:
            return controller.reset()
        except (OSError, TimeoutError, ValueError):
            return JSONResponse({"error": "the base station could not be reset"}, status_code=502)

    @app.get("/api/truth")
    def truth():
        return {"entries": controller.truth()}

    @app.get("/api/stage")
    def stage(station: str = "clay", curves: str = "", farm: str = ""):
        if any(day and not DAY.fullmatch(day) for day in (curves, farm)):
            return JSONResponse({"error": "bad day"}, status_code=400)
        try:
            return controller.stage(station, curves, farm)
        except KeyError:
            return JSONResponse({"error": "unknown sensor"}, status_code=404)
        except (OSError, TimeoutError, ValueError):
            return JSONResponse({"error": "the base station cannot be reached"}, status_code=502)

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    @app.get("/stage")
    def stage_page():
        return FileResponse(STATIC / "stage.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
