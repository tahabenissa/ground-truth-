"""The server intruder (P3), for the demo only: rewrites one saved reading directly in the database.

It has no network.  It waits for a command in the private control folder.

Settings (environment): CONTROL_DIR, DB_FILE.
"""

from __future__ import annotations

import os
import signal
import sqlite3
import threading
from pathlib import Path

from .attacks import INTRUDER_FILE, CommandFile
from .contract import BY_SLUG, VARIABLES

DAYS_BACK = 2       # an already saved day, not the one being written right now


def rewrite(db_file: str | Path, slug: str, variable: str, amount: float) -> str | None:
    """Add ``amount`` to one saved value.  Returns the day that was changed."""
    if variable not in VARIABLES:
        raise ValueError(f"unknown variable {variable}")
    station = BY_SLUG[slug].id
    db = sqlite3.connect(str(db_file), timeout=5)
    try:
        row = db.execute("SELECT day FROM readings WHERE station_id = ? ORDER BY day DESC LIMIT 1 OFFSET ?",
                         (station, DAYS_BACK)).fetchone()
        if row is None:
            return None
        with db:
            db.execute(f"UPDATE readings SET {variable} = {variable} + ? WHERE station_id = ? AND day = ?",
                       (amount, station, row[0]))
        return row[0]
    finally:
        db.close()


def main() -> int:
    commands = CommandFile(Path(os.environ.get("CONTROL_DIR", "/control")) / INTRUDER_FILE)
    db_file = os.environ.get("DB_FILE", "/data/base.sqlite")
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    handled = (commands.current() or {}).get("id")
    print("intruder waiting", flush=True)
    while not stop.wait(0.2):
        command = commands.current()
        if not command or command.get("id") == handled:
            continue
        handled = command.get("id")
        if command.get("action") == "rewrite":
            try:
                day = rewrite(db_file, command["target"], command["variable"], command["amount"])
                print(f"rewrote {command['target']} {command['variable']} on {day}", flush=True)
            except (sqlite3.Error, KeyError, ValueError) as error:
                print(f"rewrite failed: {error!r}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
