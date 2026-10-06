# 06 — Project plan

Written 6 October 2026. Target: submit **Monday 2 November**, one day ahead of the 3 November deadline. That is four weeks.

## Questions for the organizers

Send these now, in one message, to the contact address on page 2 of the brief. The first two block final design.

1. **Which are the official reference datasets for Track 1**, and where are they obtained?
2. **What is the common standard scenario** for Track 1: the attack, its parameters, the data split, and the metric definitions?
3. Is a **satellite dissemination link to a maritime VSAT terminal carrying an EO-derived hazard product** in scope for Track 1, or does the track intend a specific link such as an EO satellite downlink to a ground station?
4. Which Phase 1 deadline holds: **3 November** (page 2) or **8 November** (page 1)?
5. **Report format:** page limit, template, file type?
6. **How is the repository submitted** while keeping it anonymous?
7. Is a fully simulated radio link acceptable provided the data carried is authentic public EO data?

If the answer to question 3 is "no", the architecture survives: the origin, trust, detection and evaluation modules are unchanged and only the link model and scenario are swapped. Do not start the link-specific work in week 2 without this answer, or at least without accepting that risk knowingly.

## Schedule

### Week 1 — 6 to 12 October: foundations

Goal: an alert goes from EO data to the vessel over a clean simulated link.

- Send the organizer questions.
- Repository skeleton, neutral git identity, pinned environment, test runner.
- Pick the case-study event and download the EO data; write the loader and checksum.
- Hazard product generator and payload codec.
- Modem and channel: transmit chain, noise channel, receiver.
- **Gate:** bit-error-rate curve matches theory.
- Trust module: keys, sign, verify, sequence, hash chain, with unit tests.
- Threat-model section of the report drafted from [03-threat-model.md](03-threat-model.md).

### Week 2 — 13 to 19 October: attacks and first defence

Goal: the with/without comparison exists for the core attack.

- Full channel model: offsets, phase noise, fading, vessel motion.
- Transmitter fingerprints.
- Attacks S1 to S5: injection, modification, replay, suppression.
- Heartbeat and chain-gap detection.
- Feature extraction, including the residual features.
- Detector S (statistical).
- Scenario runner and metrics; first headline table for C0 versus C1.
- **Gate:** forged "no danger" is accepted in C0 and blocked in C1, end to end, from one command.

### Week 3 — 20 to 26 October: detection and evaluation

Goal: every number the rubric asks for exists in draft.

- Detector M (one-class) and the supervised reference.
- Threshold selection on validation data; freeze.
- Remaining attacks S6 to S8.
- Semantic plausibility layer and fusion.
- Evasion suite V1 to V9.
- Standard scenario S-STD on the official data (as soon as known).
- Latency, memory and overhead measurement.
- Architecture, signal-processing and detector sections of the report drafted.
- **Gate:** all three result tables filled, even if rough.

### Week 4 — 27 October to 2 November: harden and write

Goal: a stranger can reproduce it and the report reads cleanly.

- Full runs with final seeds; confidence intervals.
- Final figures.
- Report complete by **Thursday 29 October**; internal review Friday.
- Fresh-clone reproduction test on a second laptop by someone who did not write the code.
- Anonymity checklist ([01-phase1-requirements.md](01-phase1-requirements.md#anonymity-checklist)).
- README and documentation pass.
- **Freeze Sunday 1 November. Submit Monday 2 November.**

## Workstreams

Five workstreams for up to five members. Assign by role; one person owns each.

| Stream | Owns | Main deliverable |
|---|---|---|
| **A — EO data and alerts** | `data`, `alert`, semantic limits derived from data | Authentic hazard products; dataset documentation; plausibility rules |
| **B — Link and signal processing** | `phy`, `features` | Validated modem and channel; feature extraction |
| **C — Trust and security** | `trust`, `attacks`, threat model | Trust anchor, envelope, verifier; attack and evasion implementations |
| **D — Detection and evaluation** | `detect`, `eval` | Detectors S and M, fusion, metrics, all tables and figures |
| **E — Integration and report** | `response`, scripts, repository, report | One-command pipeline, reproducibility, the anonymous report |

Interfaces between streams are fixed in week 1 (array shapes, dataclasses, config keys) so work proceeds in parallel. Stream C's attacks act on stream B's output and stream D consumes both: agree the IQ and feature formats first.

## Mapping work to points

| Rubric line | Pts | Stream | Evidence in the submission |
|---|---|---|---|
| Threat model & relevance | 15 | C, A | Threat-model section; EO framing; cited incidents |
| Architecture & trust mechanism | 15 | C, E | Diagrams; envelope spec; tested verifier; measured overhead |
| Signal processing | 15 | B | Link model; BER validation; feature figures |
| Detector design & evaluation | 20 | D | Two detectors compared; ROC; TPR at fixed FPR; ablation |
| Standard scenario & evasion | 20 | D, C | S-STD results; evasion suite; capture-versus-detection curve |
| Feasibility, affordability, local execution | 10 | E | Laptop CPU run time; zero-cost bill of materials; one command |
| Clarity & reproducibility | 5 | E | README; pinned environment; fresh-clone test |

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Official datasets or standard scenario arrive late or differ from our assumptions | High | High | Ask today; keep loaders and scenarios pluggable; reserve time in week 3 |
| Jury judges the maritime-alert framing as off-topic for an EO challenge | Medium | High | Lead with the EO-derived product and provenance; ask question 3; use real EO data throughout |
| Modem takes longer than planned | Medium | High | Keep the waveform minimal; BER gate in week 1; no compliant DVB-S2 |
| Simulated attacks are trivially separable, making results look too good to be credible | Medium | Medium | Realistic clean-channel variability; evasion suite; report where detection fails |
| Detector overfits to our own attacker | Medium | High | One-class training; held-out attack type; frozen thresholds |
| False-alarm rate too high once fading is realistic | Medium | Medium | Temporal voting; slow baseline adaptation; report the trade-off curve |
| Scope creep (dashboard, real radio, deep learning) | High | Medium | Priority list in [01-phase1-requirements.md](01-phase1-requirements.md#priority-order-if-time-runs-short); those are Phase 2 |
| Anonymity breach through git history or metadata | Medium | High — possible disqualification | Neutral identity before the first commit; checklist; final scan |
| Report written in the last two days | High | Medium | Draft each section in the week its work is done |
| Results not reproducible on another machine | Medium | Medium | Pinned versions; fresh-clone test in week 4 |

## Definition of done for Phase 1

- [ ] Report covers all six deliverables and all five required metrics, with the official standard scenario.
- [ ] One command reproduces every table and figure on a laptop CPU.
- [ ] With/without comparison shows the attack succeeding undefended and failing defended.
- [ ] At least one evasion experiment per defence layer, with limits stated.
- [ ] Tests pass on a fresh clone.
- [ ] Anonymity checklist complete.
- [ ] Submitted by 2 November.

## Looking ahead to Phase 2

Carries 70 % of the final score. Design choices now that pay off later:

- **Replayable demo.** Save IQ and message traces from scenario runs so an attack can be replayed live from a file.
- **Held-out attack.** The one-class approach and the generalisation experiment are preparation for exactly this criterion and for the first tie-break.
- **Crew-facing view.** A simple bridge display showing TRUSTED / DEGRADED / UNTRUSTED makes a seven-minute pitch land; keep `response` output structured so a display can be added without touching the core.
- **Low false alarms.** Second tie-break. Keep the false-alerts-per-day number visible from the start.
