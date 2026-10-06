# 05 — Evaluation plan

Covers **standard scenario & evasion (20 pts)** and the evaluation half of **detector design & evaluation (20 pts)**, plus the five metrics the brief requires.

## The claim we are testing

> With the defence, a false or suppressed hazard alert does not reach the crew as trusted information; without it, it does. The defence costs little, rarely cries wolf, and still holds against an attacker who knows how it works — up to limits we state.

Every experiment below supports or bounds one part of that sentence.

## Data

### Official reference datasets

**Not yet known.** The brief requires them for the standard scenario and does not list them. Until the organizers answer, the pipeline is built so that a dataset is a loader plus a config entry, and nothing else depends on which one it is.

### Candidate authentic public data for our own scenarios

To be confirmed against the official list. Check each licence and record the exact version and date range used.

| Role | Candidate | Why |
|---|---|---|
| Storm hazard | IBTrACS tropical-cyclone best tracks (NOAA) | Satellite-derived position and intensity over time; ideal for kinematic plausibility limits |
| Sea-state hazard | Copernicus Marine Service wave analysis and forecast (significant wave height) | Assimilates satellite altimetry; directly drives routing decisions; covers the Mediterranean |
| Surface wind | Scatterometer ocean-wind products (for example ASCAT) | A pure remote-sensing observation of the hazard |
| Vessel positions | Public AIS archives | Realistic tracks to decide which vessel receives which alert |
| Case study | A documented Mediterranean storm, for example Storm Daniel (September 2023) or Medicane Ianos (September 2020) | A real, regionally relevant event to anchor the demo |

The radio channel is simulated; the content travelling through it is real. If a suitable public IQ recording of a satellite downlink is available, it is used to sanity-check that the clean-channel feature distributions are realistic.

### Splits

| Set | Content | Used for |
|---|---|---|
| Train | Clean frames only | Fitting baselines and the one-class model |
| Validation | Clean frames + attacks with one parameter range | Choosing thresholds and *k-of-n* |
| Test | Clean frames + attacks with **different** parameter ranges and seeds | Every reported number |
| Held-out | An attack **type** absent from validation | Generalisation claim |

Different time periods of the EO data and different random seeds for each set. Thresholds are frozen before the test set is touched.

## Configurations compared

| ID | Configuration | Purpose |
|---|---|---|
| **C0** | No security | The "without" baseline: what the crew sees today |
| **C1** | Provenance only (L1 + heartbeat) | What cryptography alone achieves |
| **C2** | Signal detector only (L2) | What a legacy terminal with no keys can achieve |
| **C3** | Full system (L1 + L2 + L3) | The proposal |

Reporting C1 and C2 separately is what shows each layer earns its place.

## Scenarios

### S-STD — official standard scenario

Run exactly as specified once known, with the official data and the official metric definitions. Reported first and separately in the report.

### Attack suite

| ID | Scenario | Attack | Varied parameters |
|---|---|---|---|
| S0 | Clean operation | none | Es/N0, fading depth, vessel motion — measures false alarms |
| S1 | Forged "no danger" | A1 + A5 | Attacker-to-genuine power ratio, frequency and timing offset |
| S2 | Fabricated hazard | A2 | Same |
| S3 | Byte modification | A3 | Which field is changed |
| S4 | Replay | A4 | Age of the replayed message; RF or byte level |
| S5 | Suppression | A5 | Jamming power; silent drop |
| S6 | Delay and reorder | A6 | Delay length |
| S7 | Signature stripping | A7 | — |
| S8 | Stolen issuer key | A8 | Plausible vs implausible content |

Sweep Es/N0 over the realistic operating range and run each point over many seeds.

### Evasion suite

| ID | Evasion | Question answered |
|---|---|---|
| V1 | Power matching (E1) | At what attacker-to-genuine power ratio does detection fall below a useful level? And at that ratio, does the attack still succeed in capturing the receiver? |
| V2 | Impairment mimicry (E2) | How closely must the attacker match frequency, timing and level? |
| V3 | Low and slow (E3) | Does a gradual ramp drag the baseline along? With and without baseline freezing |
| V4 | Through the transponder (E4) | What remains detectable when downlink characteristics are shared? |
| V5 | Baseline poisoning (E5) | Effect of an attacker present during training |
| V6 | In-window replay (E6) | Is there any window in which a replay is accepted? |
| V7 | Heartbeat replay (E7) | Can suppression be hidden? |
| V8 | Plausible lie with stolen key (E8) | Confirms the stated residual risk |
| V9 | White-box attacker | Attacker tunes parameters against the actual thresholds |

The key plot for V1 and V2 is a **capture-versus-detection** curve: on one axis the probability the attacker's frame is the one decoded, on the other the probability the attack is flagged. The attacker wants high capture and low detection; the plot shows whether such a region exists and how small it is.

Evasion results are reported including the failures. A defence presented with no weak point is less convincing than one with a measured boundary.

## Metrics and how each is measured

### Detection quality

| Metric | Definition |
|---|---|
| Detection rate (TPR) | Attacked frames flagged / attacked frames; also per attack type |
| Precision, F1 | At the chosen operating point |
| ROC-AUC, PR-AUC | Threshold-free comparison of detectors S and M |
| TPR at fixed FPR | Detection rate at 1 % and 0.1 % false-positive rate — more informative than AUC for a safety system |
| **Attack success rate** | Fraction of attacks whose false content ends up displayed to the crew as TRUSTED. This is the headline number for C0 versus C3 |
| Missed-alert rate | Fraction of genuine hazards the crew never sees as TRUSTED or DEGRADED |

Report at two levels: **frame level** (the detector) and **alert level** (what the crew experiences).

### False alarms

- False-positive rate per frame on S0.
- **False alerts per 24 hours** of clean operation at the configured heartbeat and traffic rate — the number an operator actually cares about.
- Broken down by cause: fading, low SNR, vessel motion.
- Second tie-break in Phase 2, so it gets its own table.

### Latency

| Quantity | Measured as |
|---|---|
| Detection latency | Frames, and time at the configured symbol rate, from attack onset to first flag |
| Suppression detection time | Time from the first dropped message to the DEGRADED state; bounded by the heartbeat period plus margin |
| Processing latency | Wall-clock time added per frame by feature extraction, detection and verification |
| End-to-end alert delay | Origin signing to crew display, with and without the defence |

### Memory

- Peak resident memory of the vessel-side process, with and without the defence.
- Size on disk of the trained model and the stored baselines.
- Persistent state on the vessel in bytes.

### Security overhead

- Bytes added per alert (envelope, signature, provenance fields) as an absolute number and as a share of the message.
- Heartbeat traffic in bits per second and as a share of an assumed link capacity.
- Sign time at the origin, verify time at the vessel.
- CPU time per frame for the defence relative to the bare receiver.

### Statistical rigour

- Every rate with a confidence interval (Wilson for proportions, bootstrap for AUC).
- Several independent seeds per configuration; report mean and spread.
- State the number of frames behind every figure.
- State the hardware (CPU model, RAM, OS) and software versions.

## Result tables to fill

Headline table, alert level:

| Scenario | C0 attack success | C1 | C2 | C3 | C3 detection latency |
|---|---|---|---|---|---|
| S1 forged "no danger" | | | | | |
| S2 fabricated hazard | | | | | |
| S3 modification | | | | | |
| S4 replay | | | | | |
| S5 suppression | | | | | |
| S6 delay / reorder | | | | | |
| S7 signature stripping | | | | | |
| S8 stolen key | | | | | |

Detector comparison, frame level, on the test set:

| Detector | ROC-AUC | TPR @ 1 % FPR | TPR @ 0.1 % FPR | Held-out attack TPR | Time per frame | Memory |
|---|---|---|---|---|---|---|
| S statistical | | | | | | |
| M one-class | | | | | | |
| Supervised reference | | | | | | |

Cost table:

| Component | Bytes per alert | Time | Peak memory |
|---|---|---|---|
| Envelope + signature | | | |
| Heartbeat | | | |
| Feature extraction | | | |
| Detector S | | | |
| Detector M | | | |
| Total vs bare receiver | | | |

## Figures for the report

1. System architecture.
2. Bit-error rate versus Es/N0 against theory (receiver validation).
3. Feature distributions, clean versus attacked, for the three or four most discriminative features.
4. Residual-power feature over time through an overshadowing attack.
5. ROC curves, detectors S and M, per attack type.
6. Capture-versus-detection curve under power matching and mimicry.
7. Attack success rate, C0 to C3, per scenario.
8. Timeline of one attack as the crew sees it, without and with the defence.
9. False alerts per day versus detection rate as the threshold moves.

## Reproducibility

- One command regenerates every table and figure from a fresh clone.
- Each experiment is a YAML file under `scenarios/`; the report cites the file name beside each result.
- Seeds fixed and recorded; dependency versions pinned.
- Data fetched by script with checksum verification; nothing large committed.
- A reduced "quick" mode finishes in a few minutes for reviewers; the full mode reproduces the report numbers.
