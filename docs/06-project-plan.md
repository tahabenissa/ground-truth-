# 06 — Project plan

Track 2 — False-Data Injection, in-situ sensing. Written 6 October 2026. Target: submit **Monday 2 November**, one day ahead of the 3 November deadline. That is four weeks.

## Questions for the organizers

Send these now, in one message, to the contact address on page 2 of the brief. The first two block final design.

1. **Which are the official reference datasets for Track 2**, and where are they obtained?
2. **What is the common standard scenario** for Track 2: the injection, its parameters, the data split, and the metric definitions?
3. Are **ocean buoys feeding maritime hazard alerts** in scope as the in-situ segment, or does the track intend a specific sensor type (weather stations, soil moisture, river gauges)?
4. Which Phase 1 deadline holds: **3 November** (page 2) or **8 November** (page 1)?
5. **Report format:** page limit, template, file type?
6. **How is the repository submitted** while keeping it anonymous?
7. Is it acceptable to emulate sensors by replaying authentic historical records and to inject attacks into them in software?

If the official data turns out to be a different kind of sensor, the architecture survives: trust, detection, response and evaluation are unchanged, and only the data loader, the variable list and the physical-consistency rules are swapped. The maritime story would then become a secondary case study rather than the main one — decide that as soon as the answer arrives.

## Schedule

### Week 1 — 6 to 12 October: data and foundations

Goal: authentic readings flow from an emulated sensor to the hazard service, signed and verified.

- Send the organizer questions.
- Repository skeleton, neutral git identity, pinned environment, test runner.
- Choose stations and the case-study storm; download in-situ and reference data; loaders and checksums.
- Label clean, fault and storm periods.
- Sensor emulation and message-level telemetry.
- Trust module: keys, enrolment, sign, verify, sequence, hash chain, with unit tests.
- Quality control tests.
- Hazard rule and signed alert.
- Threat-model section of the report drafted from [03-threat-model.md](03-threat-model.md).
- **Gate:** one station replayed end to end, clean, producing sensible hazard levels through the real storm.

### Week 2 — 13 to 19 October: residuals, injections, first defence

Goal: the with/without comparison exists for the core attack.

- Temporal model and innovation residual.
- Physical-consistency residuals.
- Neighbour residual.
- Collocation with satellite and model reference; cross-source residual.
- **Gate:** residuals on clean data are small and stay small during the real storm.
- Injection library S1 to S8 at all three positions, with exact labels.
- Detector S (statistical).
- Scenario runner and metrics; first headline table for C0, C1 and C2.
- **Gate:** storm masking by replay produces a wrong alert in C0 and not in the defended configuration, from one command.

### Week 3 — 20 to 26 October: detection and evaluation

Goal: every number the rubric asks for exists in draft.

- Fingerprint and replay residuals.
- Detector M (one-class) and the supervised reference.
- Threshold selection on validation data; freeze.
- Fusion, quarantine, substitution.
- Remaining scenarios S9 to S12.
- Evasion suite V1 to V10, including the stealth budget.
- Standard scenario S-STD on the official data (as soon as known).
- Compact signing mode and its overhead trade-off.
- Latency, memory and overhead measurement.
- Architecture, signal-processing and detector sections of the report drafted.
- **Gate:** all four result tables filled, even if rough.

### Week 4 — 27 October to 2 November: harden and write

Goal: a stranger can reproduce it and the report reads cleanly.

- Full runs with final seeds; confidence intervals.
- Held-out station and held-out injection results.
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
| **A — Data and remote sensing** | `data`, reference collocation, cross-source residual | In-situ and satellite data ready to use; storm and fault labels; dataset documentation |
| **B — Signal processing** | `processing` | Quality control, temporal model, physical, spatial and fingerprint residuals; the validation gate |
| **C — Trust and attacks** | `trust`, `sensor`, `transport`, `attacks`, threat model | Signed records, verifier, ledger; injection and evasion library |
| **D — Detection and evaluation** | `detect`, `eval` | Detectors S and M, fusion, metrics, all tables and figures |
| **E — Integration and report** | `response`, `hazard`, scripts, repository, report | One-command pipeline, response policy, reproducibility, the anonymous report |

Interfaces between streams are fixed in week 1: the table schema for readings, the residual vector layout, the label format for injections, and the config keys. Stream C's injections act on stream A's data, stream B's residuals consume both, and stream D consumes the residuals — agree the reading and residual formats first.

## Mapping work to points

| Rubric line | Pts | Stream | Evidence in the submission |
|---|---|---|---|
| Threat model & relevance | 15 | C, A | Threat-model section; injection taxonomy; ground-truth framing |
| Architecture & trust mechanism | 15 | C, E | Diagrams; record spec; tested verifier; ledger; measured overhead |
| Signal processing | 15 | B, A | Five residual families; validation on clean data including a storm |
| Detector design & evaluation | 20 | D | Two detectors against a QC baseline; ROC; TPR at fixed FPR; ablation |
| Standard scenario & evasion | 20 | D, C | S-STD results; evasion suite; stealth budget |
| Feasibility, affordability, local execution | 10 | E | Laptop CPU run time; zero-cost bill of materials; one command |
| Clarity & reproducibility | 5 | E | README; pinned environment; fresh-clone test |

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Official datasets or standard scenario arrive late or are a different sensor type | High | High | Ask today; keep loaders and physics rules pluggable; reserve time in week 3 |
| Detector flags real storms as attacks | High | High | Detect on residuals, not raw values; validation gate in week 2; storm-period false-alarm metric |
| Satellite collocation is harder than expected (formats, sparse passes, access registration) | Medium | High | Start in week 1; fall back to reanalysis as the continuous reference; keep satellite passes as a stronger check where available |
| Reference data is not independent of the buoys | Medium | Medium | Prefer satellite-only products; state the limitation |
| Real sensor faults contaminate "clean" data | High | Medium | Use provider QC flags; report fault detection separately |
| Injected attacks are trivially separable, making results look too good | Medium | Medium | QC-only baseline; evasion suite; stealth budget; report where detection fails |
| Detector overfits to our own injection library | Medium | High | One-class training; held-out injection type and station; frozen thresholds |
| Time-correlated data leaks between train and test | Medium | High | Split by time and station only; block bootstrap |
| Scope creep (dashboard, deep learning, more sensor types) | High | Medium | Priority list in [01-phase1-requirements.md](01-phase1-requirements.md#priority-order-if-time-runs-short) |
| Anonymity breach through git history or metadata | Medium | High — possible disqualification | Checklist; export to a clean history before submission |
| Report written in the last two days | High | Medium | Draft each section in the week its work is done |
| Results not reproducible on another machine | Medium | Medium | Pinned versions; fresh-clone test in week 4 |

## Definition of done for Phase 1

- [ ] Report covers all six deliverables and all five required metrics, with the official standard scenario.
- [ ] One command reproduces every table and figure on a laptop CPU.
- [ ] With/without comparison shows the storm-masking injection producing a wrong alert undefended and not when defended.
- [ ] False-alarm rate reported separately for real storm periods.
- [ ] At least one evasion experiment per defence layer, with the stealth budget stated.
- [ ] Tests pass on a fresh clone.
- [ ] Anonymity checklist complete.
- [ ] Submitted by 2 November.

## Looking ahead to Phase 2

Carries 70 % of the final score. Design choices now that pay off later:

- **Replayable demo.** A scenario is a config file plus recorded data, so the storm-masking attack can be replayed live: true sea state, falsified readings, the detector firing, the alert holding.
- **Held-out attack.** The one-class approach and the held-out injection experiment are preparation for exactly this criterion and for the first tie-break.
- **Operator and bridge view.** A simple display showing sensor states and alert confidence makes a seven-minute pitch land; keep `response` output structured so a display can be added without touching the core.
- **Low false alarms.** Second tie-break. Keep false alarms per sensor per month, and in storms, visible from the start.
