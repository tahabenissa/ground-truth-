# 01 — Phase 1 requirements

What we must hand in by **3 November 2026**, why each item exists, and how we will know it is done.

## Framing we must get right first

The challenge is about the **Earth-observation chain**. Our idea is about **alerts reaching boats over VSAT**. These fit together only if the alert is explicitly an EO product:

> A hazard bulletin (storm, extreme sea state) is **derived from real EO data**, signed at the point of production, and delivered over the **ground link** — here the satellite forward link to a maritime VSAT terminal — to a crew that will act on it. We protect the trustworthiness of that EO-derived product across the link.

Three consequences:

- Every alert in the prototype is generated from an **authentic public EO dataset**, and carries a hash of the source product. No invented weather.
- The report says "EO-derived hazard product" and "ground link", not "boat internet security".
- Be precise about maritime reality. Official maritime safety information is broadcast through GMDSS services (NAVTEX, SafetyNET and equivalents). VSAT carries the IP services ships increasingly rely on for the same decisions: weather routing, GRIB forecast files, operator and flag-state bulletins. Our scenario is that second category. Stating this up front prevents a domain expert on the jury from dismissing the premise.

## The four things to submit

| Item | Content | Done when |
|---|---|---|
| **Anonymous report** | PDF covering the six deliverables, results, limitations | Every rubric line has a section and at least one figure or table; PDF metadata is clean |
| **GitHub repository** | Source, scenario configs, tests, docs, pinned dependencies | A fresh clone reproduces every number in the report with one command |
| **Prototype** | Runnable end-to-end simulation: alert → sign → link → attack → receive → verify → detect → respond | `run_all` completes on a laptop CPU in minutes and writes metrics and figures |
| **Documentation** | README, this `docs/` folder, dataset instructions | A stranger can install, run and understand it without contacting us |

## The six deliverables, concretely

### D1 — Threat model & segment analysis (15 pts)

Required content:

- Segment description: the chain from EO product to vessel bridge, with trust boundaries.
- Assets and the security properties each needs (origin, integrity, freshness, availability).
- Attacker profiles with capability, position, knowledge and cost.
- Enumerated attacks with preconditions, effect and real-world impact.
- Evasion strategies an informed attacker would use against our defence.
- Attack-to-control mapping and stated residual risk.
- Evidence the threat is real (published research and incidents).

Acceptance: every attack in the evaluation appears in the threat model, and every attack in the threat model is either evaluated or explicitly declared out of scope with a reason.

Specification: [03-threat-model.md](03-threat-model.md).

### D2 — Platform / architecture / trust anchor (15 pts)

Required content:

- Block diagram of the whole system and a sequence diagram of one alert.
- The trust anchor: what the root of trust is, where keys live, how the vessel is provisioned, how keys rotate.
- Provenance record: what is bound into each alert (source product hash, processing steps, issue time, sequence).
- Message format with byte-level overhead.
- Verification algorithm on the vessel, including persistent anti-replay state.
- Justification that it is affordable (software only, standard primitives).

Acceptance: the trust mechanism is implemented, unit-tested, and its overhead is measured rather than estimated.

Specification: [02-architecture.md](02-architecture.md).

### D3 — Signal processing (15 pts)

Required content:

- Waveform and framing model, with declared simplifications relative to DVB-S2.
- Channel model: noise, frequency offset, phase noise, timing, fading, vessel motion.
- Receiver chain: synchronisation, matched filtering, demodulation, decoding.
- Feature extraction from received IQ samples, with the physical reason each feature separates genuine from injected signals.
- At least one figure showing a feature distribution for genuine vs injected frames.

Acceptance: the receiver's bit-error-rate curve matches theory for the chosen modulation within a stated tolerance — this is what makes every later result credible.

Specification: [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md).

### D4 — AI or statistical detection (20 pts)

Required content:

- A statistical detector (interpretable baseline) **and** a learned detector, compared on the same data.
- Training protocol: clean data only for the main model; strict train / validation / test separation.
- Threshold selection method and the chosen operating point.
- ROC and precision-recall curves, detection rate at fixed false-alarm rates, confidence intervals.
- Ablation: which features matter.
- Latency and memory of the detector itself.

Acceptance: results are reported on test data never used for training or threshold tuning, across several random seeds.

Specification: [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md) and [05-evaluation-plan.md](05-evaluation-plan.md).

### D5 — Adversarial validation & response (20 pts, "standard scenario & evasion")

Required content:

- Results on the **official standard scenario** with the official reference data.
- Results on our own attack suite.
- Results against **adaptive attackers** who try to evade each layer, including the cases where they succeed.
- The comparison the idea promises: **without** our security vs **with** it.
- The response policy: what the system does on each verdict and what the crew sees.

Acceptance: at least one evasion experiment per defence layer, with an honest statement of where the defence stops working.

Specification: [05-evaluation-plan.md](05-evaluation-plan.md).

### D6 — Documentation using the official reference datasets (5 pts clarity + part of the 10 pts feasibility)

Required content:

- Dataset table: name, provider, licence, version or date range, download method, checksum.
- Scripts that download or locate the data; no large data committed.
- One-command reproduction, pinned dependency versions, fixed random seeds.
- Hardware used and wall-clock run time.

Acceptance: a team member who did not write the code reproduces the headline table on a different laptop.

## Mandatory metrics

The brief names five. Each must appear in the report as a number with a method.

| Metric | What we report |
|---|---|
| Detection quality | Detection rate (TPR), precision, F1, ROC-AUC, per attack type |
| False alarms | False-positive rate per frame and false alerts per day of clean operation |
| Latency | Time and number of frames from attack onset to verdict; end-to-end added delay per alert |
| Memory | Peak resident memory of the receiver-side defence; model size on disk |
| Security overhead | Extra bytes per alert, sign and verify time, share of link capacity consumed |

## Priority order if time runs short

1. End-to-end pipeline with signing, verification and one injection attack, plus the with/without comparison.
2. Statistical detector on signal features, with ROC and false-alarm numbers.
3. Replay and suppression attacks, heartbeat defence.
4. Learned detector and comparison with the statistical one.
5. Evasion experiments.
6. Semantic plausibility layer.
7. Polished figures, dashboard, extras.

Items 1–5 are the submission. Item 6 strengthens it. Item 7 is Phase 2 material.

## Anonymity checklist

Run this before submitting, even though the committee also sanitizes.

- [ ] `git config user.name` and `user.email` are neutral **before the first commit**; history contains no real identities.
- [ ] Repository is not hosted under an account or organisation name that identifies anyone (confirm the submission method with the organizers).
- [ ] No names, university, student-branch or chapter names, or logos in the report, README, code comments, licence file, figures or slides.
- [ ] PDF metadata cleared (author, creator, company).
- [ ] Notebook outputs cleared; no absolute paths containing a username.
- [ ] No screenshots showing usernames, desktops, browser profiles or chat windows.
- [ ] Source sketches and scratch notes kept out of the repository unless reviewed.
- [ ] Citations to our own prior work, if any, written in the third person.
- [ ] No dataset API keys, tokens or account names committed.
