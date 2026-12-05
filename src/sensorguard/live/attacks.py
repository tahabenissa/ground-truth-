"""The rehearsed attacks of the live demo, and how each one changes the data.

The hacked sensor uses the formulas of attacks/official.py, applied one day at a time and before signing.  This file
uses only the standard library, because it also runs inside the small sensor image.

Commands travel as small JSON files in a private Docker volume: the attacker writes them, and the sensors, the link
proxy and the intruder can only read them.  So none of them opens a network port for attack commands.
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

from .contract import VARIABLES

# Same physical limits as pipeline.LIMITS.
LIMITS = {"rh_pct": (0.0, 100.0), "wind_ms": (0.0, None), "precip_mm": (0.0, None), "solar_mj_m2": (0.0, None)}

PRESETS: tuple[dict, ...] = (
    {"id": "link-change", "position": "P2", "target": "rocky-ford", "action": "change", "variable": "temp_c",
     "magnitude": 0.12, "title": "Change a value on the link", "detail": "+12 % on the temperature inside a signed packet",
     "expect": "Signature fails. The packet is rejected, the link turns red, the station stays green."},
    {"id": "link-resend", "position": "P2", "target": "rocky-ford", "action": "resend",
     "title": "Resend old packets", "detail": "Replays readings captured earlier",
     "expect": "Sequence number too low. Rejected at once, the link turns red."},
    {"id": "link-block", "position": "P2", "target": "rock-springs", "action": "block",
     "title": "Block the packets", "detail": "Drops everything from one sensor",
     "expect": "Station turns gray while its container runs. When released, the chain shows the lost records."},
    {"id": "sensor-step", "position": "P1", "target": "clay", "action": "step", "variable": "temp_c", "magnitude": 0.12,
     "sign": 1, "relative_to": "range", "length_days": 60, "title": "Hack the sensor: step +12 %",
     "detail": "Adds 12 % of the temperature range, signed by the sensor",
     "expect": "Signature valid. The station turns orange within days, then the neighbours disagree."},
    {"id": "sensor-drift", "position": "P1", "target": "manhattan", "action": "drift", "variable": "temp_c",
     "magnitude": 0.15, "sign": 1, "relative_to": "range", "ramp_days": 30, "hold_days": 30,
     "title": "Hack the sensor: slow drift to 15 %", "detail": "Grows the error a little every day for 30 days",
     "expect": "Signature valid. Harder to see: it builds up over weeks."},
    {"id": "sensor-replay", "position": "P1", "target": "clay", "action": "replay", "length_days": 7,
     "source_offset_days": 7, "title": "Hack the sensor: replay a week", "detail": "Sends last week's readings again, freshly signed",
     "expect": "Signature valid. The copy is confirmed by day 7 at the latest."},
    {"id": "server-rewrite", "position": "P3", "target": "ashland", "action": "rewrite", "variable": "temp_c",
     "amount": 5.0, "title": "Break into the server", "detail": "Rewrites one saved temperature in the database",
     "expect": "The ledger check names the exact record that was changed."},
)
PRESET_BY_ID = {p["id"]: p for p in PRESETS}

LINK_FILE = "link.json"
INTRUDER_FILE = "intruder.json"
POWER_FILE = "power.json"       # {"id": ..., "off": ["clay"]}: sensors switched off from the demo console


def powered_off(command: dict | None, slug: str) -> bool:
    return bool(command) and slug in (command.get("off") or [])


def sensor_file(slug: str) -> str:
    return f"sensor-{slug}.json"


def write_command(folder: str | Path, name: str, command: dict) -> None:
    """Atomic, so a reader sees the old command or the new one, never half of one."""
    folder = Path(folder)
    temporary = folder / f".{name}.tmp"
    temporary.write_text(json.dumps(command), encoding="utf-8")
    os.replace(temporary, folder / name)


class CommandFile:
    """Reads a command file only when it changed."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._stamp: int | None = None
        self._command: dict | None = None

    def current(self) -> dict | None:
        try:
            stamp = self.path.stat().st_mtime_ns
        except OSError:
            self._stamp, self._command = None, None
            return None
        if stamp != self._stamp:
            try:
                self._command = json.loads(self.path.read_text(encoding="utf-8"))
                self._stamp = stamp
            except (OSError, ValueError):
                pass        # being replaced right now: keep the last good command
        return self._command


def _shifted(value: float, fraction: float, base: float, variable: str) -> float:
    new = value + fraction * base
    low, high = LIMITS.get(variable, (None, None))
    if low is not None:
        new = max(low, new)
    if high is not None:
        new = min(high, new)
    return new


def sensor_values(command: dict | None, day: str, values: list[float | None],
                  rows: dict[str, list[float | None]]) -> list[float | None]:
    """What a hacked sensor reports for ``day``.  Without an active attack, the true values."""
    if not command or command.get("action") not in ("step", "drift", "replay"):
        return values
    today, onset = date.fromisoformat(day), date.fromisoformat(command["onset"])
    k = (today - onset).days
    if k < 0:
        return values
    action = command["action"]
    if action == "replay":
        if k >= command["length_days"]:
            return values
        source = (today - timedelta(days=command["source_offset_days"])).isoformat()
        return list(rows[source]) if source in rows else values

    if action == "step":
        if k >= command["length_days"]:
            return values
        fraction = command["sign"] * command["magnitude"]
    else:
        if k >= command["ramp_days"] + command["hold_days"]:
            return values
        fraction = command["sign"] * command["magnitude"] * min((k + 1) / command["ramp_days"], 1.0)
    variable = command["variable"]
    j = VARIABLES.index(variable)
    if values[j] is None:
        return values
    base = values[j] if command["relative_to"] == "value" else command["base"]
    out = list(values)
    out[j] = _shifted(values[j], fraction, base, variable)
    return out
