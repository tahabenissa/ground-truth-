# Project docs

Working title: **Trusted hazard alerts over a maritime satellite link** (TSYP14 technical challenge, Track 1 — Secure Ground-Link Testbed).

One-sentence pitch: *an Earth-observation-derived hazard alert travels to a vessel over a VSAT forward link; we prove where it came from, verify it was not altered, replayed or suppressed, and detect injection at the signal level before the crew acts on it.*

| File | What it answers |
|---|---|
| [00-challenge-brief.md](00-challenge-brief.md) | What the challenge asks, scoring, dates, what is still unknown |
| [01-phase1-requirements.md](01-phase1-requirements.md) | Exactly what we must hand in for Phase 1, mapped to the 100 points |
| [02-architecture.md](02-architecture.md) | System architecture, modules, interfaces, message format, repo layout |
| [03-threat-model.md](03-threat-model.md) | Assets, attacker positions, attacks, evasion, controls, residual risk |
| [04-signal-processing-and-detection.md](04-signal-processing-and-detection.md) | Waveform, channel, features, statistical and ML detectors, fusion |
| [05-evaluation-plan.md](05-evaluation-plan.md) | Scenarios, baselines, metrics, how each number is measured |
| [06-project-plan.md](06-project-plan.md) | Four-week schedule, workstreams, risks, questions for the organizers |

## Read this first

1. **Two things block final design** and only the organizers can resolve them: the *official reference datasets* and the *common standard scenario*. Neither is in the two-page brief. See [06-project-plan.md](06-project-plan.md#questions-for-the-organizers).
2. **Plan for 3 November 2026, not 8 November.** The brief gives both dates; page 2 lists 03/11 as the submission deadline and 08/11 as the preselection announcement.
3. **Phase 1 is anonymous.** No names, unit names, logos or identifying repository metadata anywhere — including git author fields, PDF metadata and absolute paths in notebook outputs. Checklist in [01-phase1-requirements.md](01-phase1-requirements.md#anonymity-checklist).
