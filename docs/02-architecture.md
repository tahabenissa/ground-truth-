# 02 — Architecture

## Design principles

1. **Prevent first, detect second.** Cryptographic provenance stops forgery outright. Signal-level and semantic detection cover what cryptography cannot: suppression, a compromised key or hub, and early warning that someone is transmitting at the terminal.
2. **Silence is not safety.** The absence of an alert must be as verifiable as an alert. A signed heartbeat makes suppression visible.
3. **Unverified information may raise caution, never lower it.** A message that fails verification can never cancel or downgrade a hazard already accepted.
4. **Everything runs on a laptop.** Python, CPU only, software-emulated trust anchor, no radio hardware.
5. **Link-agnostic core.** The protected object is an EO-derived product; the link is a pluggable module. If the official standard scenario specifies a different link, only the `phy` and `scenarios` modules change.

## System overview

```mermaid
flowchart LR
    subgraph ORIGIN["Origin: hazard service (trusted)"]
        EO["Authentic public EO data"]
        GEN["Hazard product generator"]
        PROV["Provenance builder"]
        SIGN["Signer (emulated trust anchor)"]
        EO --> GEN --> PROV --> SIGN
    end

    subgraph LINK["Ground link: emulated VSAT forward link (untrusted)"]
        FRAME["Framing + CRC"]
        MOD["Modulator"]
        CHAN["Channel model"]
        FRAME --> MOD --> CHAN
    end

    subgraph ATT["Attacker (controlled test harness)"]
        INJ["Inject / overshadow"]
        REP["Replay"]
        SUP["Suppress"]
        HUB["Compromised hub or terminal"]
    end

    subgraph VESSEL["Vessel terminal (defended)"]
        RX["Receiver: sync, demod, decode"]
        FEAT["Signal feature extractor"]
        VER["Provenance verifier"]
        PHYD["Signal anomaly detector"]
        SEM["Semantic plausibility check"]
        FUSE["Trust fusion"]
        RESP["Response policy"]
        LOG["Tamper-evident log"]
        UI["Bridge display"]
        RX --> VER
        RX --> FEAT --> PHYD
        VER --> SEM
        VER --> FUSE
        PHYD --> FUSE
        SEM --> FUSE
        FUSE --> RESP --> UI
        RESP --> LOG
    end

    SIGN --> FRAME
    CHAN --> RX
    INJ -.-> CHAN
    REP -.-> CHAN
    SUP -.-> CHAN
    HUB -.-> FRAME
```

The same picture in plain text:

```
 EO data ─► hazard product ─► provenance + signature ─► framing ─► modulation ─► channel ─► receiver
                                     ▲                                 ▲            ▲           │
                                trust anchor                      compromised    RF attacker    ├─► IQ features ─► signal detector ─┐
                               (root key, offline)                 hub/terminal  (inject,       │                                   ├─► fusion ─► response ─► crew
                                                                                  replay,       └─► bits ─► verifier ─► semantic ───┘              └─► log
                                                                                  suppress)
```

## One alert, end to end

```mermaid
sequenceDiagram
    participant O as Origin
    participant L as Link
    participant A as Attacker
    participant V as Vessel
    participant C as Crew

    Note over O,V: Provisioning (once, out of band): vessel stores root public key
    O->>L: Heartbeat #41 (signed, state = no hazard)
    L->>V: Heartbeat #41
    V->>V: verify, store seq and hash
    O->>L: Alert #42 (signed, storm, links to hash of #41)
    A-->>L: Overshadow with forged "no danger"
    L->>V: Forged frame (stronger) + genuine frame (underneath)
    V->>V: signal detector flags power and offset jump
    V->>V: verifier rejects (bad signature)
    V->>C: "Untrusted message blocked. Link under attack."
    Note over V: Expected #42 missing, heartbeat timer running
    V->>C: "Alert stream interrupted. Treat as degraded."
    O->>L: Alert #42 retransmission
    L->>V: Alert #42
    V->>V: verify OK, chain OK, plausible
    V->>C: "VERIFIED: severe storm. Change route."
```

## Modules

| Module | Responsibility | Input | Output |
|---|---|---|---|
| `data` | Load authentic EO data; cache; checksum | Dataset files | Gridded or track data with source hash |
| `alert` | Turn EO data into hazard bulletins for a vessel position; encode and decode | EO data, vessel track | Alert payload |
| `trust` | Key hierarchy, signing, verification, hash chain, replay state | Payload, keys | Signed envelope / verdict |
| `phy` | Framing, modulation, channel, receiver | Bytes | IQ samples / bytes + sync metadata |
| `attacks` | Attack and evasion implementations, parameterised | Clean IQ or bytes, config | Attacked IQ or bytes + ground-truth labels |
| `features` | Per-frame signal features from IQ | IQ + sync metadata | Feature vector |
| `detect` | Statistical detector, learned detector, semantic checker, fusion | Features, verdicts | Trust level + score + reason |
| `response` | Policy engine, crew message, log | Trust level | Action, log entry |
| `eval` | Scenario runner, metrics, figures, resource measurement | Scenario config | Tables and plots |

Each module exposes plain functions over NumPy arrays or dataclasses, so any stage can be tested alone and attacks can be inserted at any boundary.

## Trust anchor and provenance

### Key hierarchy

```mermaid
flowchart TD
    ROOT["Root key (Ed25519), offline, emulated HSM"]
    ISS["Issuer key, short-lived, held by the hazard service"]
    ENV["Signed alert or heartbeat"]
    PIN["Root public key pinned in the vessel at provisioning"]
    ROOT -- "signs issuer certificate (key id, validity window)" --> ISS
    ISS -- "signs" --> ENV
    PIN -. "verifies certificate, then envelope" .-> ENV
```

- **Root of trust:** an Ed25519 root key pair. The private key stays offline; in the prototype it is a file-backed keystore behind a small `TrustAnchor` interface that only exposes `sign` and `public_key`, never the private key. That interface is what a hardware security module or secure element would implement in a real deployment.
- **Issuer key:** signs daily traffic and carries a validity window, so it can be rotated and a stolen issuer key expires.
- **Vessel:** stores only the root public key (32 bytes) plus small persistent state. No secrets on the vessel means nothing to steal from a terminal.
- **Why signatures and not a shared-key MAC:** the forward link is a broadcast to many vessels. With a shared key, any compromised terminal could forge alerts for the whole fleet.

### Signed envelope

| Field | Size | Purpose |
|---|---|---|
| `version` | 1 B | Format evolution |
| `type` | 1 B | Alert, update, cancel, heartbeat |
| `key_id` | 4 B | Which issuer key signed this |
| `seq` | 8 B | Strictly increasing counter — ordering and replay protection |
| `issued_at` | 8 B | Origin time |
| `valid_until` | 8 B | Expiry — bounds how long a replay could matter |
| `prev_hash` | 32 B | SHA-256 of the previous envelope — hash chain, detects gaps and reordering |
| `payload_len` | 2 B | |
| `payload` | variable | Hazard content and provenance record |
| `signature` | 64 B | Ed25519 over every field above |

Fixed envelope size is 128 bytes per message before the payload's provenance fields. The measured value, including the certificate when it is sent, goes in the report.

### Payload and provenance record

```
hazard:            type, severity, area (polygon or centre + radius), valid period, instruction text
provenance:
  source_product:  dataset identifier, product time, SHA-256 of the source file or subset
  processing:      ordered list of steps (name, version, parameters hash)
  generator:       software version
```

This is the "origin, time, integrity and processing history" the brief asks for, bound under one signature. A recipient can later fetch the public source product, recompute its hash and re-run the processing to audit an alert.

### Vessel verification algorithm

```
1. Parse envelope. Malformed            -> REJECT (malformed)
2. Look up issuer certificate by key_id;
   verify it against pinned root; check validity window
                                         -> REJECT (unknown or expired key)
3. Verify signature                      -> REJECT (forged or modified)
4. seq <= last accepted seq              -> REJECT (replay)
5. now > valid_until, or issued_at too far from local time
                                         -> REJECT (stale)
6. prev_hash != hash of last accepted    -> ACCEPT content, raise GAP (messages missing)
7. Persist seq and hash atomically; pass payload to semantic check
```

Persistent state is two values, `last_seq` and `last_hash`, written atomically so a power cycle cannot roll the terminal back to accept old messages.

### Heartbeat

The origin sends a signed heartbeat every *T* seconds carrying the current sequence number and a digest of the active hazard state. If the vessel sees no valid envelope for *T* plus a margin, it declares the alert stream **degraded**. This converts "the attacker blocked the storm warning" from an invisible failure into a detectable one within a bounded time.

### Time

Freshness needs a clock. The vessel's time source is assumed loosely accurate (tens of seconds). Because navigation-signal interference is a documented threat, time is treated as a soft input: sequence numbers and the hash chain carry replay protection on their own, and timestamp checks use a generous tolerance.

## Detection layers and fusion

| Layer | Looks at | Catches | Blind to |
|---|---|---|---|
| L1 Provenance verification | Bytes | Forgery, modification, replay, reordering, stale data | Stolen issuer key; suppression (without heartbeat) |
| L1b Heartbeat and chain continuity | Message timing and hashes | Suppression, selective drop | — |
| L2 Signal anomaly detection | IQ samples | A second transmitter, overshadowing, jamming, even when content is valid | Attacker inside the hub (same transmitter) |
| L3 Semantic plausibility | Alert content over time | Physically impossible or contradictory alerts, including validly signed ones | Plausible lies |

Fusion output is one of three trust levels with a reason string.

| Trust level | Condition | Crew sees | System does |
|---|---|---|---|
| **TRUSTED** | L1 pass, L2 normal, L3 plausible | Alert, marked verified | Display, log |
| **DEGRADED** | L1 pass but L2 or L3 anomalous; or chain gap; or heartbeat timeout | Alert with warning, or "alert stream interrupted" | Display with caution, log, request retransmission, advise independent confirmation |
| **UNTRUSTED** | L1 fail | "Untrusted message blocked" | Quarantine content, log, raise link-attack indicator |

Asymmetric rule applied after fusion: only a TRUSTED message may cancel or downgrade a hazard. Anything else leaves the current hazard state in force.

Detector details are in [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md).

## Technology choices

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Team familiarity, reproducibility, scientific stack |
| Numerics and DSP | NumPy, SciPy | Enough for a QPSK link; no radio framework to install |
| Crypto | `cryptography` or PyNaCl (Ed25519, SHA-256) | Standard, audited, fast, tiny signatures |
| ML | scikit-learn | CPU-only, small models, easy to reproduce |
| EO data handling | xarray, netCDF4, pandas | Standard for gridded and track data |
| Config | YAML scenario files | Every experiment is a file, not a code edit |
| Tests | pytest | |
| Plots | matplotlib | |
| Packaging | pinned `requirements.txt`; optional container file | One-command setup |

Deliberately avoided for Phase 1: GNU Radio, deep-learning frameworks, GPUs, real radio hardware. They add installation risk without adding points. A real-time demo with replayed IQ is Phase 2 material.

## Repository layout

```
.
├── README.md                  quick start, one-command reproduction
├── requirements.txt           pinned versions
├── docs/                      these documents
├── scenarios/                 YAML: standard scenario, attack suite, evasion suite
├── src/trustlink/
│   ├── data/                  dataset loaders, checksums
│   ├── alert/                 hazard generation, payload codec
│   ├── trust/                 trust anchor, sign, verify, chain, replay state
│   ├── phy/                   framing, modem, channel, receiver
│   ├── attacks/               inject, replay, suppress, insider, evasion variants
│   ├── features/              IQ feature extraction
│   ├── detect/                statistical, learned, semantic, fusion
│   ├── response/              policy, crew messages, log
│   └── eval/                  runner, metrics, resources, figures
├── scripts/
│   ├── fetch_data             download and verify datasets
│   └── run_all                reproduce every table and figure
├── tests/
├── results/                   generated; not committed
└── report/                    report source and figures
```

`trustlink` is a neutral placeholder name; rename freely as long as it identifies no one.

## Declared simplifications

Stated openly in the report so the jury sees them as choices, not gaps.

- The waveform is DVB-S2-like (QPSK, root-raised-cosine shaping, known frame header), not a compliant DVB-S2 implementation. Forward error correction is simplified.
- The radio channel is simulated. The data carried over it is authentic.
- The trust anchor is emulated in software behind a hardware-shaped interface.
- One origin, one satellite, one vessel. Fleet-scale key management is described, not built.
- Confidentiality is out of scope: hazard alerts are public information; what matters is authenticity.
