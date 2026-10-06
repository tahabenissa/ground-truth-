# 03 — Threat model

Track 2 — False-Data Injection, in-situ sensing.

## Guiding question

> Can we determine whether a disaster observation received through a satellite communication chain is trustworthy?

Under Track 2 the observation in question is an **in-situ measurement**: the ground truth itself.

## Segment under analysis

An ocean observing network of moored buoys that reports to a hazard service, which warns vessels.

```mermaid
flowchart LR
    ENV["Sea state and weather"] --> TR["Transducers"]
    TR --> LOG["Logger + firmware"]
    LOG -- "satellite telemetry" --> GW["Provider gateway"]
    GW --> ING["Ingest + database"]
    ING --> PROC["Processing + hazard decision"]
    PROC --> AL["Alert to vessels"]

    P1(["P1: at the sensor"]) -.-> TR
    P1 -.-> LOG
    P2(["P2: on the telemetry"]) -.-> GW
    P3(["P3: in the pipeline"]) -.-> ING
```

**Trust boundaries**

| Zone | Trust | Why |
|---|---|---|
| The physical environment | Ground truth | What we are trying to know |
| Transducers and logger | **Conditionally trusted** | Unattended at sea for months, physically reachable by any boat, firmware rarely updated |
| Telemetry link and provider gateway | Untrusted | Third-party infrastructure; small unauthenticated messages |
| Ingest, database, intermediate processing | Untrusted | Reachable from the internet; data is rewritten and reformatted in several hands |
| Detection and hazard decision module | Trusted | The component we build and must trust |
| Independent references (other sensors, satellites, models) | Trusted **collectively**, not individually | An attacker is assumed unable to falsify all of them consistently |

## Why in-situ sensors are exposed

- **Unattended and reachable.** A buoy sits alone at sea. Anyone with a boat can touch it.
- **Constrained.** Little power, little bandwidth, small messages: security features are the first thing left out.
- **Sparse.** There are few sensors, so each one carries a lot of weight in the picture of the sea. Falsifying one can move a decision.
- **Trusted by default.** In-situ data is what satellite products are validated against. It is rarely itself questioned.
- **Faults are common.** Biofouling, drift, storm damage and telemetry glitches are everyday events, so an operator's first explanation for odd data is "the sensor is acting up", not "we are under attack". An attacker hides behind that.
- **High-consequence decisions.** Storm warnings, routing, port closures and search-and-rescue planning rest on these readings.

## Assets and required properties

| Asset | Property | Failure means |
|---|---|---|
| A measurement | Integrity, **truthfulness** | The hazard picture is wrong |
| Measurement origin | Authenticity / provenance | A reading claims to be from a buoy it did not come from |
| Measurement time and order | Freshness | Last week's calm sea presented as now |
| Measurement stream | Availability, **detectable absence** | A storm goes unreported and nobody notices |
| Processing history | Auditability | Cannot trace an alert back to the readings behind it |
| Sensor private keys | Confidentiality | Attacker signs as the sensor |
| Sensor registry, replay state, ledger | Integrity | Verification can be subverted |
| Detector baselines and models | Integrity | Attacker teaches the detector that false is normal |

Note the distinction in the first row. **Integrity** means the reading was not changed after the sensor produced it; cryptography delivers that. **Truthfulness** means the reading reflects the sea; only cross-checking delivers that. Track 2 lives in the gap between the two.

## Attacker profiles

| ID | Position | Capability | What signatures do | Cost |
|---|---|---|---|---|
| **P1a** | At the transducer | Deceives the physical measurement: shields the anemometer, weights or tethers the buoy, heats or cools a probe, feeds a false analogue signal | **Nothing** — the sensor honestly signs what it measured | Low: a boat and simple tools |
| **P1b** | In the logger or firmware | Changes values before they are signed; may extract the sensor key | **Nothing** — false data carries a valid signature | Medium: physical access or a firmware vulnerability |
| **P2** | On the telemetry link or gateway | Reads, injects, modifies, replays, delays and drops messages | **Stops** forgery, modification and replay; does not stop dropping | Low to medium |
| **P3** | In ingest, database or intermediate processing | Rewrites stored or forwarded values; deletes records | **Stops** it, if verification happens end to end and the ledger is checked | Medium: requires an intrusion |

**Attacker knowledge levels** used in evaluation:

- **Black box:** knows what the sensors measure, not the defence.
- **Grey box:** knows the defence design and which checks exist, not thresholds or trained models.
- **White box:** knows thresholds and models; can also read the same public satellite and neighbour data we use.

**Assumed out of reach:** the offline root key; breaking Ed25519 or SHA-256; simultaneous control of a majority of sensors in a region; falsifying satellite observations.

## Injection attacks

| ID | Attack | Typical position | What happens | Impact |
|---|---|---|---|---|
| **F1** | **Bias** | P1, P2, P3 | A constant is added to or subtracted from a variable | Hazard threshold not crossed, or crossed falsely |
| **F2** | **Scaling** | P1, P2, P3 | Values multiplied by a factor, for example wave height halved | A severe sea reported as moderate |
| **F3** | **Ramp / drift** | P1, P2, P3 | A slowly growing offset | As F1, but built to stay under change detectors |
| **F4** | **Freeze** | P1, P2 | The last value is repeated | The sensor appears alive while reporting nothing new |
| **F5** | **Replay / masking** | P1b, P2, P3 | A recorded stretch of genuine calm data is played back during a storm | The storm is hidden behind perfectly realistic data |
| **F6** | **Event fabrication** | P1b, P2, P3 | A synthetic storm signature is inserted into calm data | False alarm: diversion, port closure, loss of trust in the service |
| **F7** | **Noise or spike injection** | P1, P2 | Random noise or outliers added | Degrades quality control; hides other manipulation; provokes false alarms |
| **F8** | **Suppression** | P1, P2, P3 | Readings are dropped | A gap exactly when the data matters |
| **F9** | **Delay / timestamp shift** | P2, P3 | Readings arrive late or carry altered times | The hazard picture lags reality |
| **F10** | **Coordinated injection** | Several sensors | Consistent false values at neighbouring sensors | Defeats neighbour comparison |
| **F11** | **Provenance stripping** | P2, P3 | Signature fields removed so the record looks like a legacy unsigned one | Verification silently skipped |
| **F12** | **Sensor key compromise** | P1b | Attacker signs arbitrary readings as the sensor | Forgeries pass L1 |

The motivating case from the original idea — the vessel is told "no danger, continue your route" during a real storm — is **F5 or F2 applied to the buoys upstream of the alert**. The crew never sees a forged message; they see a genuine, correctly signed alert built on false ground truth. That is the silent failure the challenge brief describes.

### STRIDE view

| STRIDE | Attacks |
|---|---|
| Spoofing | F6, F12 |
| Tampering | F1, F2, F3, F4, F5, F7, F10, F11 |
| Repudiation | A sensor's data cannot be attributed, or an operator cannot show what an alert was based on — addressed by per-sensor signatures and the ledger |
| Information disclosure | Out of scope |
| Denial of service | F8, F9 |
| Elevation of privilege | F12 |

## Evasion strategies

An informed attacker adapts to the defence. Each of these is an experiment in the evaluation.

| ID | Target | Strategy |
|---|---|---|
| **E1** | Change detection | **Slow ramp:** drift below the rate any detector can accumulate |
| **E2** | Quality control | **Stay in bounds:** keep every value inside range, rate-of-change and climatology limits |
| **E3** | Physical consistency | **Consistent multi-variable lie:** lower wave height, lower wind and raise pressure together, respecting the relationships between them |
| **E4** | Noise fingerprint | **Realistic replay:** replay the same sensor's own past data, chosen to match season and time of day, so its noise character is authentic |
| **E5** | Replay detection | **Perturbed replay:** add small noise to replayed data so it is not an exact duplicate |
| **E6** | Neighbour comparison | **Coordination:** manipulate two or more neighbouring sensors consistently |
| **E7** | Satellite reference | **Coverage gaps:** inject between satellite passes, or within the reference product's own uncertainty |
| **E8** | Learned model | **Baseline poisoning:** be present while the detector is learning what normal looks like |
| **E9** | Operators | **Fault mimicry and alarm fatigue:** make the manipulation look like an ordinary sensor fault, or provoke so many alarms that they are ignored |
| **E10** | Everything | **White-box optimisation:** search for the largest hazard-relevant change that keeps every detector score under its threshold |

E10 gives the most useful number in the whole evaluation: **how much can a fully informed attacker move the reported sea state without being caught?** If the answer is "less than the gap between hazard levels", the defence works in the sense that matters.

## Controls

| Attack | L1 provenance | L2 single-sensor analysis | L3 cross-source consistency | Outcome |
|---|---|---|---|---|
| F1 bias | Prevents at P2, P3 | Detects a step; weak on a small bias | **Detects** disagreement | Prevented in transit; detected at the sensor |
| F2 scaling | Prevents at P2, P3 | Detects broken physics between variables | **Detects** | Prevented / detected |
| F3 ramp | Prevents at P2, P3 | Weak by design of the attack | **Detects** once the offset exceeds reference uncertainty | Detected late; bounded |
| F4 freeze | — | **Detects** zero variance | Detects | Detected |
| F5 replay | **Prevents** at P2, P3 (sequence, chain) | Detects exact or near duplicates; weak on a careful replay | **Detects** — calm contradicts every witness | Prevented in transit; detected at the sensor |
| F6 fabrication | Prevents at P2, P3 | Detects unphysical onset | **Detects** | Prevented / detected |
| F7 noise, spikes | Prevents at P2, P3 | **Detects** | — | Detected |
| F8 suppression | **Detects** (cadence, chain gap) | — | Substitutes from references | Detected, not prevented |
| F9 delay | **Detects** (time versus arrival, sequence) | — | Detects lag against references | Detected |
| F10 coordinated | Prevents at P2, P3 | Each sensor still checked alone | Neighbour check defeated; **satellite reference** still holds | Partially mitigated |
| F11 stripping | **Prevents** (unsigned is never accepted) | — | — | Prevented |
| F12 key compromise | Defeated; limited by revocation | Applies unchanged | **Applies unchanged** | Detected by content |

What each layer adds beyond the others:

- **Signatures alone** close the telemetry and the pipeline completely, and do nothing at the sensor.
- **Single-sensor analysis alone** catches clumsy manipulation and ordinary faults, and is evaded by anything slow and self-consistent.
- **Cross-source consistency alone** catches a lying sensor regardless of how the lie was made, but is only as sharp as the references are dense and accurate.

The layers fail in different places, which is the argument for having all three.

## Residual risk — stated honestly

- **Small, slow, consistent manipulation inside reference uncertainty is undetectable.** The defence bounds how far an attacker can move the picture; it does not make the bound zero. The evaluation measures the bound.
- **Coordinated compromise of most sensors in a region** together with gaps in satellite coverage defeats cross-checking.
- **A sensor in an isolated location** with no neighbours and sparse satellite coverage is protected only by L1 and L2.
- **Attacks and faults look alike.** The system detects that a reading is wrong, not why. Attribution is left to the operator; the response is the same either way.
- **Availability cannot be guaranteed.** Suppression is detected and compensated, not prevented.
- **A compromised hazard service** signs false alerts regardless of the inputs. Out of scope here; the provenance record at least makes it auditable.

## Out of scope

Attacks on satellites or their data; attacks on the alert delivery link to the vessel (the Track 1 problem — the alert is signed, and that is all we claim); confidentiality; denial of service against the hazard service itself.

## Evidence the threat is real

Candidate references for the report. **Verify every title, author list, venue and year against the original before citing.**

- Liu, Ning and Reiter, "False Data Injection Attacks against State Estimation in Electric Power Grids", ACM CCS, 2009 — the foundational result that coordinated false data can pass residual-based checks. Supports F10 and E10.
- The Stuxnet case — recorded normal sensor readings were replayed to operators while the physical process was being driven out of bounds. Supports F5.
- Balduzzi, Pasta and Wilhoit, "A Security Evaluation of AIS Automated Identification System", ACSAC, 2014 — false maritime position and safety data injected with low-cost equipment. Supports the maritime relevance.
- Published work on sensor-level physical signal injection (acoustic attacks on accelerometers, electromagnetic injection into analogue sensor lines). Supports P1a.
- Operational quality-control standards for real-time ocean data, such as the IOOS QARTOD manuals — evidence that implausible data is a recognised operational problem and a source of accepted test definitions for L2.
- Public reporting and agency advisories on navigation interference affecting shipping — context for why crews already face untrustworthy signals.
