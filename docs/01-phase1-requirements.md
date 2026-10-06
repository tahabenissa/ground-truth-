# 01 — Phase 1 requirements

What we must hand in by **3 November 2026**, why each item exists, and how we will know it is done. Track 2 — False-Data Injection, in-situ sensing.

## Framing we must get right first

The challenge title is *Ground Truth Under Attack*. In-situ sensors **are** the ground truth: they calibrate and validate satellite products and they trigger warnings directly. Our scenario:

> Ocean buoys measure waves, wind and pressure and report them over a satellite telemetry link. A hazard service turns those measurements into storm and sea-state alerts for vessels. An attacker falsifies the measurements so that a real storm looks calm — or a calm sea looks dangerous. We prove where each reading came from, detect readings that are false, and stop them from reaching a ship's bridge as trusted information.

Three consequences:

- Every measurement in the prototype comes from an **authentic public in-situ dataset**. Attacks are injected into real records, so ground-truth labels are exact.
- **Earth observation is the independent witness.** A buoy that reports calm while satellite altimetry, scatterometer winds and neighbouring buoys report a storm is lying or broken. This is where the remote-sensing expertise enters, and it must be visible in the report.
- The original idea survives intact as the *consequence*: the "no danger, continue your route" message is what a successful injection produces. The satellite link is still there as one of three attack positions.

## The four things to submit

| Item | Content | Done when |
|---|---|---|
| **Anonymous report** | PDF covering the six deliverables, results, limitations | Every rubric line has a section and at least one figure or table; PDF metadata is clean |
| **GitHub repository** | Source, scenario configs, tests, docs, pinned dependencies | A fresh clone reproduces every number in the report with one command |
| **Prototype** | Runnable end-to-end pipeline: sensor reading → sign → telemetry → inject → verify → process → detect → respond → alert | `run_all` completes on a laptop CPU in minutes and writes metrics and figures |
| **Documentation** | README, this `docs/` folder, dataset instructions | A stranger can install, run and understand it without contacting us |

## The six deliverables, concretely

### D1 — Threat model & segment analysis (15 pts)

Required content:

- Segment description: sensor, logger, telemetry, gateway, processing, alert — with trust boundaries.
- Assets and the property each needs (origin, integrity, freshness, availability, plausibility).
- Attacker profiles: at the sensor, on the telemetry link, inside the data pipeline.
- A taxonomy of injection attacks with preconditions, effect and real-world impact.
- Evasion strategies an informed attacker would use.
- Attack-to-control mapping and stated residual risk.
- Evidence the threat is real.

Acceptance: every injection in the evaluation appears in the threat model, and every attack in the threat model is either evaluated or explicitly declared out of scope with a reason.

Specification: [03-threat-model.md](03-threat-model.md).

### D2 — Platform / architecture / trust anchor (15 pts)

Required content:

- Block diagram of the whole system and a sequence diagram of one reading becoming an alert.
- The trust anchor: per-sensor identity keys, where they live, how sensors are enrolled, how keys rotate and are revoked.
- Provenance record: what is bound to each reading and carried through processing into the alert.
- Record format with byte-level overhead — this matters because buoy telemetry messages are small.
- Verification algorithm at the gateway, including anti-replay state.
- Justification that it is affordable (software only, standard primitives).

Acceptance: the trust mechanism is implemented, unit-tested, and its overhead is measured rather than estimated.

Specification: [02-architecture.md](02-architecture.md).

### D3 — Signal processing (15 pts)

Required content:

- Pre-processing of sensor time series: quality control, resampling, gap handling.
- Temporal modelling: what the sensor should read next, given its own history.
- Physical-consistency residuals between variables (wind, waves, pressure).
- Spatial residuals against neighbouring sensors.
- Cross-source residuals against satellite and model reference data.
- Noise-fingerprint and replay analysis.
- At least one figure showing a residual on clean versus injected data.

Acceptance: on clean data, each residual is shown to be small and well-behaved, including **during real storms**. This is the gate that makes every later result credible.

Specification: [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md).

### D4 — AI or statistical detection (20 pts)

Required content:

- A statistical detector (interpretable baseline) **and** a learned detector, compared on the same data.
- Training protocol: clean data only for the main model; strict train / validation / test separation by time and by station.
- Threshold selection method and the chosen operating point.
- ROC and precision-recall curves, detection rate at fixed false-alarm rates, confidence intervals.
- Ablation: which residual groups matter.
- Latency and memory of the detector itself.

Acceptance: results are reported on test data never used for training or threshold tuning, and on at least one station the model never saw.

Specification: [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md) and [05-evaluation-plan.md](05-evaluation-plan.md).

### D5 — Adversarial validation & response (20 pts, "standard scenario & evasion")

Required content:

- Results on the **official standard scenario** with the official reference data.
- Results on our own injection suite.
- Results against **adaptive attackers** who try to evade each layer, including the cases where they succeed.
- The comparison the idea promises: **without** our security vs **with** it, measured as wrong alerts reaching the vessel.
- The response policy: what happens to a suspect reading, a suspect sensor, and the alert built on them.

Acceptance: at least one evasion experiment per defence layer, with an honest statement of where the defence stops working.

Specification: [05-evaluation-plan.md](05-evaluation-plan.md).

### D6 — Documentation using the official reference datasets (5 pts clarity + part of the 10 pts feasibility)

Required content:

- Dataset table: name, provider, licence, stations, date range, download method, checksum.
- Scripts that download or locate the data; no large data committed.
- One-command reproduction, pinned dependency versions, fixed random seeds.
- Hardware used and wall-clock run time.

Acceptance: a team member who did not write the code reproduces the headline table on a different laptop.

## Mandatory metrics

The brief names five. Each must appear in the report as a number with a method.

| Metric | What we report |
|---|---|
| Detection quality | Detection rate (TPR), precision, F1, ROC-AUC, per injection type; wrong-alert rate at the vessel |
| False alarms | False-positive rate per reading; false alarms per sensor per month; **false alarms during genuine storms** |
| Latency | Readings and minutes from injection onset to verdict; processing time per reading |
| Memory | Peak resident memory of the detection pipeline; model size on disk; per-sensor state |
| Security overhead | Extra bytes per reading and per telemetry message; sign and verify time |

## The central difficulty

A storm is a rare, extreme event — statistically it **looks like an anomaly**. A naive detector flags the storm itself, which is exactly when the data matters most. The whole design turns on one distinction:

- In a **real storm**, everything agrees: neighbouring buoys, satellite data, and the physics linking wind, waves and pressure.
- In an **injection**, the falsified sensor disagrees with at least one independent witness.

The report must show this explicitly, with false-alarm numbers computed on real storm periods.

## Priority order if time runs short

1. Data pipeline on authentic buoy records, signed readings, verification, and the simplest injections (bias, scaling, replay), plus the with/without comparison.
2. Quality control, temporal model and physical-consistency residuals; statistical detector with ROC and false-alarm numbers.
3. Neighbour and satellite-reference residuals; false alarms during real storms.
4. Learned detector and comparison with the statistical one.
5. Evasion experiments.
6. Response policy with sensor quarantine and substitution.
7. Polished figures, dashboard, extras.

Items 1–5 are the submission. Item 6 strengthens it. Item 7 is Phase 2 material.

## Anonymity checklist

Run this before submitting, even though the committee also sanitizes.

- [ ] `git config user.name` and `user.email` are neutral; history contains no real identities.
- [ ] Repository is not hosted under an account or organisation name that identifies anyone (confirm the submission method with the organizers).
- [ ] No names, university, student-branch or chapter names, or logos in the report, README, code comments, licence file, figures or slides.
- [ ] PDF metadata cleared (author, creator, company).
- [ ] Notebook outputs cleared; no absolute paths containing a username.
- [ ] No screenshots showing usernames, desktops, browser profiles or chat windows.
- [ ] Source sketches and scratch notes kept out of the repository unless reviewed.
- [ ] Citations to our own prior work, if any, written in the third person.
- [ ] No dataset API keys, tokens or account names committed.
