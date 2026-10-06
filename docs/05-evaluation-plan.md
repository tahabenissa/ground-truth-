# 05 — Evaluation plan

Track 2 — False-Data Injection, in-situ sensing. Covers **standard scenario & evasion (20 pts)** and the evaluation half of **detector design & evaluation (20 pts)**, plus the five metrics the brief requires.

## The claim we are testing

> With the defence, falsified sensor data does not turn into a wrong hazard alert; without it, it does. The defence costs little, does not mistake real storms for attacks, and bounds how far even a fully informed attacker can move the reported sea state.

Every experiment below supports or bounds one part of that sentence.

## Data

### Official reference datasets

**Not yet known.** The brief requires them for the standard scenario and does not list them. Until the organizers answer, the pipeline is built so that a dataset is a loader plus a config entry.

### Candidate authentic public data for our own scenarios

To be confirmed against the official list. Check each licence and record the exact stations, versions and date ranges used.

| Role | Candidate | Why |
|---|---|---|
| In-situ, primary | Moored-buoy standard meteorological records from the US National Data Buoy Center | Long public archives, many stations, waves + wind + pressure + temperature in one record, dense arrays for neighbour tests |
| In-situ, regional | Copernicus Marine in-situ products for the Mediterranean | Regional relevance |
| Satellite waves | Along-track altimeter significant wave height (Copernicus Marine multi-mission product) | Independent of the buoys |
| Satellite wind | Scatterometer ocean-surface wind (for example ASCAT) | Independent of the buoys |
| Continuous reference | ERA5 reanalysis waves, wind and pressure | Always available; fills the time between satellite passes |
| Provider QC flags | Flags shipped with the in-situ data | To label genuine sensor faults in the "clean" data |
| Case study | A documented storm that passed through a buoy array | A real extreme event for the false-alarm test and for the demo |

### What "clean" means

Real records contain genuine faults. Before injecting anything:

- periods flagged by the provider are labelled **fault**, not clean and not attack;
- the detector's behaviour on real faults is reported separately — flagging them is correct behaviour, but it is not an attack detection;
- storm periods are labelled from the reference data so false alarms can be measured on them specifically.

### Splits

| Set | Content | Used for |
|---|---|---|
| Train | Clean data, earlier years, a subset of stations | Fitting filters, regressions, baselines and the one-class model |
| Validation | A later period + injections with one parameter range | Choosing thresholds and *k-of-n* |
| Test | A still later period **including at least one real storm** + injections with different parameter ranges and seeds | Every reported number |
| Held-out station | A station absent from training | Does it transfer to a sensor it never saw? |
| Held-out injection | An injection **type** absent from validation | Generalisation claim |

Splits are by time, never random: neighbouring readings are highly correlated and a random split leaks. Thresholds are frozen before the test set is touched.

## Configurations compared

| ID | Configuration | Purpose |
|---|---|---|
| **C0** | No security | The "without" baseline |
| **C1** | Standard quality control only | What operational practice already catches |
| **C2** | Provenance only (L1) | What cryptography alone achieves |
| **C3** | L1 + single-sensor analysis (L2) | Without independent witnesses |
| **C4** | Full system (L1 + L2 + L3) | The proposal |

C1 matters: it is the fair baseline. Beating "nothing" is easy; the claim is that we beat what a careful operator already does. Reporting C2 and C3 separately shows each layer earns its place.

## Scenarios

### S-STD — official standard scenario

Run exactly as specified once known, with the official data and the official metric definitions. Reported first and separately in the report.

### Injection suite

Each run at all three attacker positions where it applies, because the same injection is *prevented* in transit and only *detected* at the sensor.

| ID | Scenario | Attack | Varied parameters |
|---|---|---|---|
| S0 | Clean operation, calm and storm | none | Period, station — measures false alarms |
| S1 | Bias | F1 | Magnitude, variable, sign |
| S2 | Scaling | F2 | Factor, variable |
| S3 | Ramp | F3 | Slope, final offset |
| S4 | Freeze | F4 | Duration |
| S5 | **Storm masking by replay** | F5 | Source period of the replay, variables replayed |
| S6 | Fabricated storm | F6 | Peak, rise time |
| S7 | Noise and spikes | F7 | Level, rate |
| S8 | Suppression | F8 | Duration, timing relative to the storm |
| S9 | Delay | F9 | Delay length |
| S10 | Coordinated | F10 | Number of sensors compromised |
| S11 | Provenance stripping | F11 | — |
| S12 | Sensor key compromise | F12 | Combined with S1–S6 |

S5 is the headline scenario: it is the original "no danger" idea expressed as a Track 2 attack.

### Evasion suite

| ID | Evasion | Question answered |
|---|---|---|
| V1 | Slow ramp (E1) | How slow must a drift be to pass, and how long does it then take to reach a hazard-relevant offset? |
| V2 | Stay in bounds (E2) | What does quality control alone miss? |
| V3 | Consistent multi-variable lie (E3) | What remains detectable when the physics is respected? |
| V4 | Realistic replay (E4) | Replay matched in season and time of day |
| V5 | Perturbed replay (E5) | How much added noise defeats similarity matching? |
| V6 | Coordination (E6) | Detection versus number of compromised neighbours |
| V7 | Coverage gaps (E7) | Detection with satellite reference available versus model-only |
| V8 | Baseline poisoning (E8) | Effect of injections present in the training period |
| V9 | Fault mimicry (E9) | Injection shaped like common sensor faults |
| V10 | White-box optimisation (E10) | The largest undetected manipulation |

The key result is the **stealth budget**: for each variable, the largest change a white-box attacker can sustain while keeping every detector under threshold, expressed in physical units and compared with the spacing between hazard levels. A defence with a stealth budget of a few tenths of a metre in wave height is useful even though it is not perfect; one with a budget of several metres is not.

Evasion results are reported including the failures. A defence presented with no weak point is less convincing than one with a measured boundary.

## Metrics and how each is measured

### Detection quality

| Metric | Definition |
|---|---|
| Detection rate (TPR) | Injected readings flagged / injected readings; per injection type and per position |
| Episode detection rate | Injection episodes with at least one flag before they end |
| Precision, F1 | At the chosen operating point |
| ROC-AUC, PR-AUC | Threshold-free comparison of detectors S and M |
| TPR at fixed FPR | Detection rate at 1 % and 0.1 % false-positive rate |
| **Wrong-alert rate** | Fraction of attack episodes in which the hazard level issued to the vessel differs from the level the true data would have produced. Headline number for C0 versus C4 |
| Missed-hazard rate | Real hazard periods for which no alert of the right level was issued |
| Estimate error under attack | Error of the sea-state estimate used for the alert, with and without the defence |

Report at three levels: **reading**, **episode**, and **alert** (what the vessel experiences).

### False alarms

- False-positive rate per reading on S0.
- **False alarms per sensor per month.**
- **False alarms during real storms**, reported as its own number. This is the test a naive anomaly detector fails.
- False quarantines: clean sensors wrongly excluded, and for how long.
- Second tie-break in Phase 2, so it gets its own table.

### Latency

| Quantity | Measured as |
|---|---|
| Detection latency | Readings, and minutes at the sensor's cadence, from injection onset to first flag and to quarantine |
| Margin to harm | Detection latency compared with the time the injection needs to change the hazard level |
| Suppression detection time | From first missing reading to the silent state |
| Processing time | Wall-clock time per reading for verification, residuals and detection |

Sensor cadence sets a floor: a detector cannot react faster than readings arrive. State the cadence beside every latency number.

### Memory

- Peak resident memory of the pipeline, with and without the defence.
- Persistent state per sensor in bytes.
- Size on disk of models and baselines.

### Security overhead

- Bytes added per reading in full and compact modes, as an absolute number and relative to the payload.
- Sign time on the sensor side, verify time at the gateway.
- For compact mode: overhead versus tamper-detection delay as batch size changes.
- CPU time per reading for the whole defence relative to plain ingestion.

### Statistical rigour

- Every rate with a confidence interval (Wilson for proportions, bootstrap for AUC). Use a block bootstrap, because readings are correlated in time.
- Several seeds for injection placement and parameters; report mean and spread.
- State the number of readings, episodes and stations behind every figure.
- State the hardware (CPU model, RAM, OS) and software versions.

## Result tables to fill

Headline table, alert level:

| Scenario | C0 wrong alerts | C1 | C2 | C3 | C4 | C4 detection latency |
|---|---|---|---|---|---|---|
| S1 bias | | | | | | |
| S2 scaling | | | | | | |
| S3 ramp | | | | | | |
| S4 freeze | | | | | | |
| S5 storm masking by replay | | | | | | |
| S6 fabricated storm | | | | | | |
| S7 noise and spikes | | | | | | |
| S8 suppression | | | | | | |
| S9 delay | | | | | | |
| S10 coordinated | | | | | | |
| S11 provenance stripping | | | | | | |
| S12 key compromise | | | | | | |

Detector comparison, reading level, on the test set:

| Detector | ROC-AUC | TPR @ 1 % FPR | TPR @ 0.1 % FPR | Held-out injection TPR | Held-out station TPR | FPR in storms | Time per reading | Memory |
|---|---|---|---|---|---|---|---|---|
| Quality control only | | | | | | | | |
| S statistical | | | | | | | | |
| M one-class | | | | | | | | |
| Supervised reference | | | | | | | | |

Ablation, which residual groups matter:

| Residuals used | TPR @ 1 % FPR | FPR in storms |
|---|---|---|
| Temporal only | | |
| + physical | | |
| + fingerprint | | |
| + spatial | | |
| + cross-source (all) | | |

Cost table:

| Component | Bytes per reading | Time per reading | Memory |
|---|---|---|---|
| Record + signature, full mode | | | |
| Record + signature, compact mode | | | |
| Quality control | | | |
| Residual generation | | | |
| Detector S | | | |
| Detector M | | | |
| Total vs plain ingestion | | | |

## Figures for the report

1. System architecture.
2. Map of stations and reference coverage for the case study.
3. Residuals on clean data, calm versus real storm (the validation gate).
4. One storm-masking attack over time: true data, injected data, each residual, the verdict.
5. Residual distributions, clean versus injected, for the most discriminative residuals.
6. ROC curves, quality control versus detector S versus detector M.
7. Wrong-alert rate, C0 to C4, per scenario.
8. Stealth budget per variable against hazard-level spacing.
9. Detection versus number of coordinated sensors, with and without the satellite reference.
10. Overhead versus tamper-detection delay for compact-mode batch size.

## Reproducibility

- One command regenerates every table and figure from a fresh clone.
- Each experiment is a YAML file under `scenarios/`; the report cites the file name beside each result.
- Seeds fixed and recorded; dependency versions pinned.
- Data fetched by script with checksum verification; nothing large committed.
- A reduced "quick" mode on one station and a short period finishes in a few minutes for reviewers; the full mode reproduces the report numbers.
