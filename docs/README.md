# Project docs

Working title: **Trusted ocean ground truth for maritime hazard alerts** (TSYP14 technical challenge, Track 2 — False-Data Injection, in-situ sensing segment).

One-sentence pitch: *ocean buoys are the ground truth behind storm and sea-state alerts sent to vessels; we prove each reading's origin, detect false data injected at the sensor, in the telemetry or in the pipeline, and stop a manipulated measurement from becoming a "no danger" message on a ship's bridge.*

| File | What it answers |
|---|---|
| [00-challenge-brief.md](00-challenge-brief.md) | What the challenge asks, scoring, dates, what is still unknown |
| [01-phase1-requirements.md](01-phase1-requirements.md) | Exactly what we must hand in for Phase 1, mapped to the 100 points |
| [02-architecture.md](02-architecture.md) | System architecture, modules, trust anchor, record format, repo layout |
| [03-threat-model.md](03-threat-model.md) | Assets, attacker positions, injection attacks, evasion, controls, residual risk |
| [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md) | Time-series processing, residuals, statistical and ML detectors, fusion |
| [05-evaluation-plan.md](05-evaluation-plan.md) | Data, scenarios, baselines, metrics, how each number is measured |
| [06-project-plan.md](06-project-plan.md) | Four-week schedule, workstreams, risks, questions for the organizers |

## Read this first

1. **Two things block final design** and only the organizers can resolve them: the *official reference datasets* and the *common standard scenario* for Track 2. Neither is in the two-page brief. See [06-project-plan.md](06-project-plan.md#questions-for-the-organizers).
2. **Plan for 3 November 2026, not 8 November.** The brief gives both dates; page 2 lists 03/11 as the submission deadline and 08/11 as the preselection announcement.
3. **Phase 1 is anonymous.** No names, unit names, logos or identifying repository metadata anywhere — including git author fields, PDF metadata and absolute paths in notebook outputs. Checklist in [01-phase1-requirements.md](01-phase1-requirements.md#anonymity-checklist).

## What changed when we moved from Track 1 to Track 2

| | Track 1 version | Track 2 version (current) |
|---|---|---|
| Protected segment | Satellite link to the vessel | **In-situ sensors** (ocean buoys) and their data path |
| What the attacker falsifies | The alert message on the link | **The measurements** the alert is computed from |
| Signal processing | Radio samples, modem, channel | **Sensor time series**: quality control, filtering, residuals |
| Detector input | Per-frame radio features | Per-reading residuals against history, physics, neighbours and satellite data |
| Role of Earth observation | Source of the alert | **Independent reference** that a false reading must contradict |
| Kept from the original idea | — | The maritime disaster-alert scenario, the "no danger" attack, the with/without comparison, the satellite telemetry link as one attack position |

No radio simulation is needed any more, which removes the riskiest engineering item from the schedule.
