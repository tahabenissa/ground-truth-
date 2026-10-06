# 02 — Architecture

Track 2 — False-Data Injection, in-situ sensing.

## Design principles

1. **Prevent what can be prevented, detect the rest.** Signing each reading at the sensor stops falsification in transit and in the pipeline. It cannot stop a sensor that is itself compromised or physically deceived — that sensor signs false data with a valid key. Detection exists for that case.
2. **Never trust a sensor alone.** Each reading is checked against the sensor's own history, the physics linking its variables, neighbouring sensors, and satellite observations.
3. **A real storm is not an anomaly.** Extreme readings are accepted when independent witnesses agree. The detector looks for *disagreement*, not for *extremes*.
4. **Suspect data may raise caution, never lower it.** A reading that fails any check can never be the reason a hazard is cancelled or downgraded.
5. **Silence is not safety.** A sensor that stops reporting is treated as degraded, not as calm.
6. **Everything runs on a laptop.** Python, CPU only, software-emulated trust anchor, no hardware.
7. **Dataset-agnostic core.** A dataset is a loader plus a config entry. If the official reference data is a different kind of in-situ sensor, only the `data` module and the physics rules change.

## System overview

```mermaid
flowchart LR
    subgraph FIELD["Field: in-situ sensor node"]
        TR["Transducers: waves, wind, pressure, temperature"]
        LOG["Data logger"]
        SE["Sensor key (emulated secure element)"]
        TR --> LOG --> SE
    end

    subgraph TEL["Telemetry (untrusted)"]
        LINK["Satellite telemetry link"]
        GW["Provider gateway"]
        LINK --> GW
    end

    subgraph SVC["Hazard service (defended)"]
        VER["L1 Provenance verifier"]
        PRE["Pre-processing and quality control"]
        RES["Residual generator"]
        DS["Detector S: statistical"]
        DM["Detector M: learned"]
        FUS["Fusion"]
        POL["Response policy"]
        HAZ["Hazard product generator"]
        LEDGER["Tamper-evident ledger"]
        VER --> PRE --> RES
        RES --> DS --> FUS
        RES --> DM --> FUS
        VER --> FUS
        FUS --> POL --> HAZ
        POL --> LEDGER
    end

    subgraph REF["Independent references"]
        NB["Neighbouring sensors"]
        EO["Satellite observations and model fields"]
    end

    subgraph SHIP["Consumer"]
        ALERT["Signed alert with provenance"]
        BRIDGE["Vessel bridge"]
        ALERT --> BRIDGE
    end

    SE --> LINK
    GW --> VER
    NB --> RES
    EO --> RES
    HAZ --> ALERT

    A1(["P1: at the sensor"]) -.-> TR
    A2(["P2: on the telemetry"]) -.-> LINK
    A3(["P3: in the pipeline"]) -.-> GW
```

The same picture in plain text:

```
 transducers ─► logger ─► sign ─► satellite telemetry ─► gateway ─► verify ─► QC ─► residuals ─► detectors ─► fusion ─► policy ─► hazard product ─► signed alert ─► vessel
      ▲                               ▲                     ▲                          ▲
   P1: physical or              P2: inject, replay,    P3: modify stored         neighbours +
   firmware compromise          modify, drop           or forwarded data         satellite reference
```

## One reading, end to end

```mermaid
sequenceDiagram
    participant S as Buoy
    participant T as Telemetry
    participant A as Attacker
    participant H as Hazard service
    participant R as References
    participant V as Vessel

    Note over S,H: Enrolment (once): sensor public key registered and signed by the root
    S->>T: Reading #1041 signed (waves 5.8 m, wind 24 m/s, pressure falling)
    A-->>T: Replace with replayed calm reading from last week
    T->>H: Replayed reading
    H->>H: L1: sequence number already seen -> REJECT
    Note over H: Expected #1041 missing -> sensor marked SUSPECT
    R->>H: Neighbour buoys and satellite pass show rough sea
    H->>H: Hazard computed from trusted sources only
    H->>V: Signed alert: severe sea state. Confidence DEGRADED (one sensor under attack)
    Note over A,H: Variant: attacker controls the buoy firmware and signs false calm data
    S->>H: Reading #1042 validly signed, waves 0.9 m
    H->>H: L1 pass. L2: impossible drop. L3: contradicts neighbours and satellite
    H->>H: Sensor QUARANTINED, reading excluded
    H->>V: Alert unchanged. Hazard stays in force
```

## Modules

| Module | Responsibility | Input | Output |
|---|---|---|---|
| `data` | Load authentic in-situ records and reference data; checksum; station metadata | Dataset files | Time-indexed tables per station; reference fields |
| `sensor` | Emulate a sensor node: replay authentic readings in time order, sign them | Station record, sensor key | Signed reading records |
| `trust` | Root and sensor keys, enrolment, signing, verification, hash chain, replay state, ledger | Reading, keys | Signed record / verdict |
| `transport` | Emulate telemetry at message level: loss, delay, reordering, batching | Records | Records as received |
| `attacks` | Injection and evasion library, parameterised, at any of the three positions | Clean stream, config | Attacked stream + exact labels |
| `processing` | Quality control, resampling, temporal model, all residuals | Verified readings, references | Residual vector per reading |
| `detect` | Statistical detector, learned detector, fusion | Residuals, L1 verdict | Per-reading verdict + sensor state + reason |
| `response` | Quarantine, substitution, policy, alert confidence | Verdicts | Accepted data set, actions |
| `hazard` | Turn accepted data into a hazard level for an area; sign the alert | Accepted data | Signed alert with provenance |
| `eval` | Scenario runner, metrics, resource measurement, figures | Scenario config | Tables and plots |

Each module exposes plain functions over tables and arrays, so any stage can be tested alone and an injection can be inserted at any boundary.

## Trust anchor and provenance

### Key hierarchy

```mermaid
flowchart TD
    ROOT["Root key (Ed25519), offline, held by the network operator"]
    SK["Sensor key, one per buoy, in an emulated secure element"]
    HK["Hazard-service key"]
    REC["Signed reading"]
    AL["Signed alert"]
    ROOT -- "signs enrolment certificate (sensor id, location, validity)" --> SK
    ROOT -- "signs service certificate" --> HK
    SK -- "signs" --> REC
    HK -- "signs" --> AL
    REC -. "hash referenced in" .-> AL
```

- **Root of trust:** an offline Ed25519 root key held by the network operator. It only signs certificates.
- **Sensor identity:** each sensor has its own key pair generated on the device; the private key never leaves it. In the prototype this is a file-backed keystore behind a small `SecureElement` interface exposing only `sign` and `public_key` — the interface a hardware secure element would implement.
- **Enrolment:** the root signs a certificate binding the sensor's public key to its identifier, deployment position and validity window. The hazard service keeps a registry of enrolled sensors.
- **Revocation:** a sensor judged compromised is removed from the registry; its later readings are rejected at L1.
- **Why one key per sensor:** compromising one buoy must not let the attacker speak for any other. It also means every false reading is attributable to a specific device.

### Signed reading record

| Field | Size | Purpose |
|---|---|---|
| `version` | 1 B | Format evolution |
| `type` | 1 B | Reading, status, heartbeat |
| `sensor_id` | 4 B | Which sensor |
| `key_id` | 2 B | Which sensor key (rotation) |
| `seq` | 4 B | Strictly increasing counter — ordering and replay protection |
| `t_obs` | 8 B | Observation time at the sensor |
| `prev_hash` | 32 B | SHA-256 of the previous record — hash chain, detects gaps, reordering and history rewriting |
| `payload_len` | 2 B | |
| `payload` | variable | Measured values, fixed-point encoded, plus sensor status flags |
| `signature` | 64 B | Ed25519 over every field above |

Fixed overhead is **118 bytes per record**. That is large next to a payload of a few dozen bytes, and buoy telemetry messages are small, so two modes are implemented and compared:

| Mode | How | Overhead per reading | Cost |
|---|---|---|---|
| **Full** | Every reading individually signed and chained | 118 B | Highest bandwidth |
| **Compact** | Chain hash truncated; one signature covers a batch of *N* readings | Falls roughly as 1/*N* | A tampered reading is only caught when its batch closes; one lost reading invalidates the batch unless handled |

The measured trade-off between overhead and time-to-detect goes in the report. It is a real engineering decision for constrained sensors and a good place to show judgement.

### Gateway verification algorithm

```
1. Parse record. Malformed                    -> REJECT (malformed)
2. sensor_id not in registry, or revoked,
   or certificate outside validity             -> REJECT (unknown sensor)
3. Verify signature with the sensor's key      -> REJECT (forged or modified)
4. seq <= last accepted seq for this sensor    -> REJECT (replay)
5. t_obs implausible versus arrival time
   and expected reporting cadence              -> REJECT (stale) or FLAG (delayed)
6. prev_hash != hash of last accepted record   -> ACCEPT, raise GAP (readings missing)
7. Persist seq and hash; pass reading to processing
```

Per-sensor persistent state is two values: `last_seq` and `last_hash`.

### Cadence watchdog

Sensors report on a fixed schedule. If no valid record arrives within the expected interval plus a margin, the sensor is marked **silent**. Silence removes the sensor from hazard computation and lowers alert confidence; it is never interpreted as calm conditions.

### Provenance through to the alert

The hazard service signs each alert together with a compact provenance record:

```
hazard:         type, level, area, valid period
inputs:         list of (sensor_id, seq range, chain hash) actually used
excluded:       list of (sensor_id, reason) quarantined, silent or rejected
references:     satellite / model products consulted, with product time and hash
processing:     ordered steps (name, version, parameters hash)
confidence:     TRUSTED or DEGRADED, with reason
```

A vessel, or an auditor afterwards, can see exactly which measurements justified an alert, which were set aside and why. This is the "origin, time, integrity and processing history" the brief asks for.

### Tamper-evident ledger

Accepted records, verdicts and issued alerts are appended to a hash-chained log. Anyone holding a later chain head can prove that earlier entries were not altered or removed. This addresses an attacker inside the pipeline (P3) rewriting stored data after verification.

## Detection layers and fusion

| Layer | Evidence | Catches | Blind to |
|---|---|---|---|
| **L1 Provenance** | Signature, sequence, chain, cadence | Forgery, modification and replay in transit or in the pipeline; suppression | A compromised or physically deceived sensor — the data is validly signed |
| **L2 Single-sensor signal analysis** | The sensor's own history, noise character and physics between its variables | Bias, scaling, freeze, spikes, crude replay, impossible dynamics | A slow, physically consistent manipulation |
| **L3 Cross-source consistency** | Neighbouring sensors; satellite observations; model fields | A sensor that disagrees with independent witnesses — including validly signed, internally plausible lies | Coordinated manipulation of many sensors; gaps in satellite coverage |

Per-reading verdict and sensor state:

| Verdict | Condition | Effect |
|---|---|---|
| **ACCEPT** | L1 pass, L2 and L3 normal | Used for hazard computation |
| **SUSPECT** | L1 pass, but L2 or L3 anomalous; or chain gap | Excluded from any computation that would lower a hazard; logged; counts toward quarantine |
| **REJECT** | L1 fail | Discarded; logged; link or pipeline attack indicator raised |

| Sensor state | Condition | Effect |
|---|---|---|
| **Trusted** | Normal | Used |
| **Quarantined** | Sustained SUSPECT verdicts | Excluded; value substituted from neighbours and satellite reference; operator notified |
| **Silent** | Cadence watchdog expired | Excluded; confidence lowered |
| **Revoked** | Operator decision | Rejected at L1 |

Alert confidence is **TRUSTED** when enough trusted sensors and references agree, otherwise **DEGRADED** with a stated reason. The asymmetric rule applies last: a hazard level may only be lowered on the strength of ACCEPTed readings from Trusted sensors.

Detector details are in [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md).

## Technology choices

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Team familiarity, reproducibility, scientific stack |
| Time series and numerics | pandas, NumPy, SciPy | Standard |
| Reference data | xarray, netCDF4 | Standard for gridded satellite and model products |
| Crypto | `cryptography` or PyNaCl (Ed25519, SHA-256) | Standard, audited, fast, small signatures |
| ML | scikit-learn | CPU-only, small models, easy to reproduce |
| Config | YAML scenario files | Every experiment is a file, not a code edit |
| Tests | pytest | |
| Plots | matplotlib | |
| Packaging | pinned `requirements.txt`; optional container file | One-command setup |

Deliberately avoided for Phase 1: deep-learning frameworks, GPUs, real sensor hardware, radio simulation. They add risk without adding points.

## Repository layout

```
.
├── README.md                  quick start, one-command reproduction
├── requirements.txt           pinned versions
├── docs/                      these documents
├── scenarios/                 YAML: standard scenario, injection suite, evasion suite
├── src/sensorguard/
│   ├── data/                  in-situ and reference loaders, checksums, station metadata
│   ├── sensor/                sensor node emulation
│   ├── trust/                 keys, enrolment, sign, verify, chain, ledger
│   ├── transport/             telemetry emulation
│   ├── attacks/               injection and evasion library
│   ├── processing/            QC, temporal model, residuals
│   ├── detect/                statistical, learned, fusion
│   ├── response/              quarantine, substitution, policy
│   ├── hazard/                hazard level, signed alert
│   └── eval/                  runner, metrics, resources, figures
├── scripts/
│   ├── fetch_data             download and verify datasets
│   └── run_all                reproduce every table and figure
├── tests/
├── results/                   generated; not committed
└── report/                    report source and figures
```

`sensorguard` is a neutral placeholder name; rename freely as long as it identifies no one.

## Declared simplifications

Stated openly in the report so the jury sees them as choices, not gaps.

- Sensors are emulated by replaying authentic historical records in time order. No physical sensor is used.
- Telemetry is modelled at message level (loss, delay, reordering), not at radio level.
- The secure element is emulated in software behind a hardware-shaped interface.
- Attacks are injected into authentic clean records. This gives exact labels; it also means our attacker is only as clever as our injection library, which is why evasion and a held-out injection type are tested.
- The hazard rule is a simple, documented threshold scheme. The contribution is trust in the inputs, not a new forecasting method.
- Confidentiality is out of scope: ocean observations are public.
