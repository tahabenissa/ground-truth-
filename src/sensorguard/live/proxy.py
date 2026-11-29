"""The link proxy: the road between the sensors and the base station.

Normally it forwards every packet untouched.  Under a man-in-the-middle attack (P2) it changes, resends or blocks the
packets of one sensor.  It holds no key, so it can never produce a valid signature.

Settings (environment): UPSTREAM_URL, CONTROL_DIR, PORT.
"""

from __future__ import annotations

import http.client
import os
import struct
import threading
import urllib.error
import urllib.request
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sensorguard.trust import record as rec

from .attacks import LINK_FILE, CommandFile
from .contract import VARIABLES

MAX_RECORD_BYTES = 4096
CAPTURED_PER_SENSOR = 30
TIMEOUT_S = 2.0


def changed(raw: bytes, variable: str, magnitude: float) -> bytes:
    """The same packet with one value changed.  The signature is left as it was, because the proxy has no key."""
    offset = rec.HEADER_SIZE + 1 + 4 * VARIABLES.index(variable)
    value = struct.unpack(">i", raw[offset : offset + 4])[0]
    return raw[:offset] + struct.pack(">i", round(value * (1 + magnitude))) + raw[offset + 4 :]


class Link:
    """Decides what happens to each packet.  No network here, so it can be tested directly."""

    def __init__(self) -> None:
        self.captured: dict[int, deque] = defaultdict(lambda: deque(maxlen=CAPTURED_PER_SENSOR))
        self._lock = threading.Lock()

    def route(self, raw: bytes, command: dict | None) -> tuple[list[bytes], bool]:
        """(packets to forward, whether to answer "accepted" to the sensor without forwarding)."""
        try:
            record = rec.decode(raw)
        except rec.MalformedRecord:
            return [raw], False
        with self._lock:
            history = self.captured[record.sensor_id]
            oldest = history[0] if history else None
            if record.type == rec.READING:
                history.append(raw)
        if not command or command.get("sensor_id") != record.sensor_id:
            return [raw], False
        action = command.get("action")
        if action == "block":
            return [], True             # the sensor believes it was delivered, so the chain shows the hole later
        if record.type != rec.READING:
            return [raw], False         # heartbeats pass: the honest sensor stays alive
        if action == "change":
            return [changed(raw, command["variable"], command["magnitude"])], False
        if action == "resend" and oldest is not None:
            return [raw, oldest], False
        return [raw], False


def _forward(url: str, raw: bytes) -> tuple[int, bytes]:
    request = urllib.request.Request(f"{url}/ingest", data=raw, method="POST",
                                     headers={"Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
            return reply.status, reply.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (OSError, TimeoutError, http.client.HTTPException):
        return 502, b'{"decision":"reject","reason":"upstream"}'


def _handler(link: Link, commands: CommandFile, upstream: str):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def _answer(self, code: int, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/healthz":
                self._answer(200, b'{"status":"ok"}')
            elif self.path == "/clock":
                try:
                    with urllib.request.urlopen(f"{upstream}/clock", timeout=TIMEOUT_S) as reply:
                        self._answer(reply.status, reply.read())
                except (OSError, TimeoutError, http.client.HTTPException):
                    self._answer(502, b'{"error":"upstream"}')
            else:
                self._answer(404, b'{"error":"not found"}')

        def do_POST(self) -> None:
            size = int(self.headers.get("Content-Length") or 0)
            if self.path != "/ingest" or not 0 < size <= MAX_RECORD_BYTES:
                self.close_connection = True
                self._answer(400, b'{"decision":"reject","reason":"bad_request"}')
                return
            raw = self.rfile.read(size)
            packets, fake_ok = link.route(raw, commands.current())
            if fake_ok:
                self._answer(200, b'{"decision":"accept","reason":"ok"}')
                return
            code, body = _forward(upstream, packets[0])
            for extra in packets[1:]:
                _forward(upstream, extra)
            self._answer(code, body)

    return Handler


def main() -> int:
    upstream = os.environ.get("UPSTREAM_URL", "http://base:8000").rstrip("/")
    commands = CommandFile(Path(os.environ.get("CONTROL_DIR", "/control")) / LINK_FILE)
    server = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), _handler(Link(), commands, upstream))
    server.daemon_threads = True
    print(f"link proxy forwarding to {upstream}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
