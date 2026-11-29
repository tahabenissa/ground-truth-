"""Warm start: the clean past each station's detectors need before the demo begins."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from .contract import DEMO_START, STATIONS, VARIABLES
from .store import Store

MANIFEST = "manifest.json"


def load_history(store: Store, folder: str | Path, before: str = DEMO_START) -> int:
    """Load each station's file once. Refuses a changed file, or any day on or after the demo start."""
    folder = Path(folder)
    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    if manifest["before"] != before:
        raise ValueError(f"history was prepared for a demo starting {manifest['before']}, not {before}")

    rows = []
    for station in STATIONS:
        path = folder / f"{station.slug}.csv"
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != manifest["sha256"][path.name]:
            raise ValueError(f"{path.name} does not match its checksum")
        for row in csv.DictReader(content.decode("utf-8").splitlines()):
            if row["date"] >= before:
                raise ValueError(f"{path.name} holds {row['date']}, on or after the demo start {before}")
            rows.append((station.id, row["date"],
                         *[float(row[name]) if row[name] != "" else None for name in VARIABLES]))
    if store.history_days() != len(rows):
        store.add_history(rows)
    return store.history_days()
