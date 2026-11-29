"""Create the keys and certificates of the live network.

    python -m sensorguard.live.enrol                 writes live/keys/
    python -m sensorguard.live.enrol --force         replaces existing keys

Layout (live/keys/ is ignored by Git):

    root/root.key                 signs the certificates; never mounted in a container
    base/trust.json               root public key + one public certificate per station
    sensors/<slug>/station.key    one private key, mounted only in that sensor's container
    control/control.token         lets the attacker page ask the base station for a reset
    control/attacker.password     the password of the attacker page (user name: attacker)
"""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
from pathlib import Path

from sensorguard.trust.enrolment import Certificate, Registry, issue_certificate
from sensorguard.trust.keys import FileSecureElement, generate_root

from .contract import CERT_VALID_FROM, CERT_VALID_TO, STATIONS

TRUST_FILE = "trust.json"
CONTROL_TOKEN = "control.token"
ATTACKER_PASSWORD = "attacker.password"


def _certificate_to_json(cert: Certificate) -> dict:
    return {
        "sensor_id": cert.sensor_id,
        "key_id": cert.key_id,
        "public_key": cert.public_key.hex(),
        "latitude": cert.latitude,
        "longitude": cert.longitude,
        "valid_from": cert.valid_from,
        "valid_to": cert.valid_to,
        "signature": cert.signature.hex(),
    }


def _certificate_from_json(item: dict) -> Certificate:
    return Certificate(
        sensor_id=item["sensor_id"],
        key_id=item["key_id"],
        public_key=bytes.fromhex(item["public_key"]),
        latitude=item["latitude"],
        longitude=item["longitude"],
        valid_from=item["valid_from"],
        valid_to=item["valid_to"],
        signature=bytes.fromhex(item["signature"]),
    )


def enrol(out: str | Path, force: bool = False) -> Path:
    """Create the root key, one key per station, and the public trust file."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        if not force:
            raise FileExistsError(f"{out} already holds keys; use --force to replace them")
        shutil.rmtree(out)
    for folder in ("root", "base", "sensors"):
        (out / folder).mkdir(parents=True, exist_ok=True)

    root = generate_root(out / "root" / "root.key")
    certificates = []
    for station in STATIONS:
        folder = out / "sensors" / station.slug
        folder.mkdir()
        key = FileSecureElement.generate(folder / "station.key")
        certificates.append(issue_certificate(
            root,
            sensor_id=station.id,
            public_key=key.public_key(),
            position=(station.latitude, station.longitude),
            valid_from=CERT_VALID_FROM,
            valid_to=CERT_VALID_TO,
        ))
    trust = {"root_public_key": root.public_key().hex(),
             "certificates": [_certificate_to_json(c) for c in certificates]}
    path = out / "base" / TRUST_FILE
    path.write_text(json.dumps(trust, indent=2) + "\n", encoding="utf-8")
    control_secrets(out)
    return path


def control_secrets(out: str | Path) -> Path:
    """The token for private commands and the attacker-page password.  Existing ones are kept."""
    folder = Path(out) / "control"
    folder.mkdir(parents=True, exist_ok=True)
    for name, make in ((CONTROL_TOKEN, lambda: secrets.token_hex(32)), (ATTACKER_PASSWORD, lambda: secrets.token_urlsafe(18))):
        path = folder / name
        if not path.exists():
            path.write_text(make() + "\n", encoding="utf-8")
            try:
                path.chmod(0o600)
            except (OSError, NotImplementedError):      # pragma: no cover - platform dependent
                pass
    return folder


def load_registry(path: str | Path) -> Registry:
    """Read the trust file. A certificate the root did not sign raises ValueError."""
    trust = json.loads(Path(path).read_text(encoding="utf-8"))
    registry = Registry(bytes.fromhex(trust["root_public_key"]))
    for item in trust["certificates"]:
        registry.enrol(_certificate_from_json(item))
    return registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the keys of the live network.")
    parser.add_argument("--out", default="live/keys")
    parser.add_argument("--force", action="store_true", help="replace existing keys")
    parser.add_argument("--control-only", action="store_true", help="only add the attacker-page password and control token")
    args = parser.parse_args(argv)
    if args.control_only:
        print(f"control secrets ready in {control_secrets(args.out)}")
        return 0
    try:
        path = enrol(args.out, args.force)
    except FileExistsError as error:
        print(error)
        return 1
    print(f"{len(STATIONS)} stations enrolled, public trust file: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
