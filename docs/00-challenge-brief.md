# 00 — Challenge brief

Source: *Ground Truth Under Attack: Securing the Earth Observation Chain* (TSYP14 technical challenge, two-page brief). Everything below is taken from that document unless marked **[ours]**.

## What the challenge is about

Earth-observation (EO) products drive decisions in agriculture, insurance, water management and disaster response. Their trustworthiness depends on evidence of **origin, time, integrity and processing history** across the sensing, communication and product chain. Plausible-looking data may still be untrustworthy, and the failure can be silent: the pipeline keeps running while a corrupted observation reaches the analyst.

Four focus areas: **provenance, integrity verification, anomaly detection, controlled adversarial testing.**

The prototype must combine three kinds of expertise: remote sensing, signal/image processing, and computational intelligence / security analytics.

## Tracks (choose exactly one)

| Track | Segment | Our choice |
|---|---|---|
| 1 — Secure Ground-Link Testbed | ground link | no (first plan, dropped) |
| 2 — False-Data Injection | in-situ sensing | **Yes** |
| 3 — Trust the Pixel | imagery | no |

The brief says nothing more about each track than its title and segment. **[ours]** We read Track 2 as: measurements from sensors in the field are falsified, and the team must prove origin and detect the falsification before it corrupts a decision.

## Six mandatory deliverables

1. Threat model & segment analysis
2. Platform / architecture / trust anchor
3. Signal / image processing
4. AI or statistical detection
5. Adversarial validation & response
6. Documentation using the official reference datasets

## Challenge goal

- Use authentic public data.
- Apply the common standard scenario.
- Detect or prevent the attack.
- Report **detection quality, false alarms, latency, memory and security overhead**.
- No purchase required: a software or emulated trust anchor and local laptop execution are valid.

## Phases

| | Phase 1 | Phase 2 |
|---|---|---|
| Nature | Anonymous report + code | Working prototype + live or replayable attack demo |
| Deliverables | Anonymous report, GitHub repository, prototype, documentation | Final prototype, pitch |
| Anonymity | **Fully anonymous** | Non-anonymous |
| Weight | 30 % | 70 % |
| Outcome | Up to 7 finalists | 3 winners |
| Pitch | — | English, 7 min + 3 min Q&A |

The administrative committee assigns a team code and sanitizes the repository before forwarding it to the jury.

## Dates

| Event | Date |
|---|---|
| Infosession | 20/09/2026 |
| First submission deadline | **03/11/2026** |
| Preselection announcement | 08/11/2026 |
| Final deadline | 11/12/2026 |

> **Inconsistency in the brief.** Page 1 says "Phase 1 … Deadline: 8 November 2026" and "Phase 2 Deadline: 11 December 2026". Page 2 lists 03/11 as the first submission deadline and 08/11 as the preselection announcement. **[ours]** We plan against 3 November and ask the organizers to confirm.

## Scoring

Final score = 30 % × Phase 1 + 70 % × Phase 2.

**Phase 1 (100 points)**

| Criterion | Points |
|---|---|
| Threat model & relevance | 15 |
| Architecture & trust mechanism | 15 |
| Signal / image processing | 15 |
| Detector design & evaluation | 20 |
| Standard scenario & evasion | 20 |
| Feasibility, affordability & local execution | 10 |
| Clarity & reproducibility | 5 |

**Phase 2 (100 points)**

| Criterion | Points |
|---|---|
| End-to-end functional prototype | 20 |
| Provenance / security control | 15 |
| Processing & local detection | 15 |
| Held-out standard attack & evasion | 20 |
| Metrics, efficiency & accessibility | 10 |
| Documentation & reproducibility | 10 |
| Pitch & technical questions | 10 |

**Tie-break order:** held-out attack/evasion score, then lower false-alarm rate, then documented jury decision. No bonus points.

## Rules

- Student Branches only; maximum 5 members per team.
- Exactly one track.
- The official reference datasets must be used for the standard evaluation scenario.
- Phase 1 anonymous, Phase 2 non-anonymous.

## What the scoring tells us **[ours]**

- **40 of 100 Phase 1 points are evaluation** (detector evaluation 20 + standard scenario & evasion 20). A beautiful design with thin measurements loses to a simple design with rigorous numbers.
- **Evasion is scored explicitly, twice,** and held-out attack/evasion is the first tie-break in Phase 2. The detector must be judged against an attacker who knows it exists, and it must generalise to injections it was not tuned on. This pushes us toward one-class / anomaly methods trained on clean sensor data rather than a classifier trained on our own injected samples.
- **False-alarm rate is the second tie-break.** Report it prominently and pick operating points deliberately.
- **Feasibility and local execution are worth 10 points.** Everything must run on a laptop, CPU only, from one command.

## What the brief does not tell us

These are open and must be obtained from the organizers or the infosession material:

1. The list of **official reference datasets** for Track 2.
2. The definition of the **common standard scenario** (which injection, which parameters, which metrics, which split).
3. Report format: page limit, template, language, file type.
4. How the repository is submitted so anonymity holds (link to an anonymous account, archive upload, or something else).
5. Whether Track 2 intends a specific kind of in-situ sensor (for example weather stations, soil moisture or river gauges) and whether ocean buoys are in scope.
