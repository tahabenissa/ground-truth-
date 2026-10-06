# 04 — Signal processing and detection

Track 2 — False-Data Injection, in-situ sensing. Covers two rubric lines: **signal processing (15 pts)** and **detector design & evaluation (20 pts)**.

## Core idea

A true measurement has to agree with four things at once: **what the sensor said a moment ago, what its other variables say, what nearby sensors say, and what satellites see.** An attacker who changes one number breaks at least one of those agreements. Signal processing turns each agreement into a **residual** — the difference between what was reported and what was expected. On clean data residuals are small noise, storm or no storm. Under injection, at least one of them moves. The detectors watch residuals, never raw values.

This is what lets the system accept a 7-metre sea during a real storm and reject a 1-metre sea reported in the middle of it.

## Pipeline

```
verified readings -> quality control -> resampling and gap handling -> temporal model
                  -> residuals: temporal | physical | spatial | cross-source | fingerprint
                  -> detector S (statistical) + detector M (learned) -> fusion -> verdict
```

## Variables

Typical moored-buoy observations: significant wave height, dominant and average wave period, wave direction, wind speed and gust, wind direction, sea-level pressure, air temperature, sea-surface temperature. The exact set comes from the dataset; the code treats variables generically through a per-dataset configuration.

## Stage 1 — Quality control

Standard real-time tests, following established operational practice for oceanographic data. They remove ordinary faults and catch crude injections cheaply.

| Test | Flags |
|---|---|
| Gross range | Value outside sensor or physical limits |
| Climatological range | Value outside what this location sees in this season |
| Spike | A single point far from its neighbours in time |
| Rate of change | Change between consecutive readings faster than physically possible |
| Flat line | The same value repeated too many times |
| Timing | Reading off the expected cadence, duplicated or out of order |

Quality-control flags are both a filter and a set of detector inputs. They are deliberately the **weakest** layer: a competent attacker stays inside all of them (evasion E2), and the report says so.

## Stage 2 — Resampling and gaps

Readings are placed on the sensor's regular reporting grid. Short gaps are marked, not filled; a residual that depends on a missing value is itself marked missing. Nothing is silently interpolated, because an interpolated value looks exactly like a smooth injection.

## Stage 3 — Residuals

### R1 — Temporal residual (innovation)

A per-variable state-space model (level plus trend, with noise variances fitted on clean data) run as a **Kalman filter**. At each step it predicts the next reading and its uncertainty; the **innovation** is reported minus predicted, normalised by the predicted standard deviation.

- Catches: steps (F1), freezes (F4), spikes (F7), abrupt fabricated events (F6).
- Does not catch: slow ramps (F3) — the filter follows them, by design.
- Storm behaviour: a real storm builds over hours and the filter tracks it; process noise is fitted on data that includes storms so genuine build-up is not flagged.

### R2 — Physical-consistency residuals

Relationships between variables at the same sensor.

| Relationship | Residual |
|---|---|
| Wind and waves | Observed wave height minus what the recent wind history can sustain. Strong sustained wind with a flat sea, or a high wind-sea with no wind, is suspicious. A regression fitted on clean data gives the expected value and spread |
| Wave steepness | Height relative to wavelength (from period) cannot exceed the breaking limit |
| Height and period | Wave height and period move together along a known band; a scaled height with an unscaled period falls outside it |
| Pressure and wind | A rapid pressure fall accompanies strengthening wind; one without the other is unusual |
| Gust and mean wind | Gust factor stays within a narrow range |
| Air and sea temperature | Their difference changes slowly |

- Catches: single-variable manipulation (F1, F2 on one variable), and replay (F5) when only some variables are replayed.
- Does not catch: a manipulation that changes all variables consistently (E3).

### R3 — Spatial residual

Each sensor's value is predicted from its neighbours, using a regression fitted on clean data with **time lags**, because weather systems travel: what one buoy sees now, another saw a few hours ago. The residual is reported minus predicted, normalised by the prediction's spread, which grows with distance.

- Catches: any manipulation of one sensor that the others do not share, however it was produced.
- Does not catch: coordinated manipulation of the neighbours (F10); sensors with no neighbours.

### R4 — Cross-source residual (Earth observation)

The sensor is compared with an independent, non-in-situ estimate at its location:

| Reference | What it gives | Limitation |
|---|---|---|
| Satellite altimeter | Significant wave height along the ground track | Only when a pass comes close enough in space and time |
| Satellite scatterometer | Ocean surface wind | Twice-daily at best per platform; degraded in heavy rain and near coasts |
| Model analysis or reanalysis fields | Gridded waves, wind, pressure, continuous in time | Smooth; underestimates sharp extremes; assimilates some in-situ data |

Processing steps: collocate reference to sensor in space and time, apply a bias correction fitted on clean data, and normalise the difference by the combined uncertainty. When no satellite pass is available the model field is used with a wider tolerance, and the residual records which reference was used.

- Catches: a lying sensor even when it is internally consistent and its neighbours are also compromised.
- Does not catch: manipulation smaller than reference uncertainty; injections timed between satellite passes when the model is too smooth to disagree (E7).

Two points to state openly in the report. First, if a reference product has itself assimilated the buoy, it is not fully independent — prefer satellite-only products where possible and say which were used. Second, this residual is where the remote-sensing chapter's expertise is doing real work.

### R5 — Fingerprint and replay residuals

| Feature | Catches |
|---|---|
| High-frequency noise level versus the sensor's own baseline | Synthetic or smoothed data that is "too clean"; added noise |
| Short-lag autocorrelation and quantisation pattern | Data from a different source or resolution |
| Maximum similarity between the recent window and the sensor's own archive | Replay (F5): an exact or near-exact match to past data is not something nature produces |
| Diurnal-phase consistency | Replayed data taken from a different time of day |

## Residual validation gate

Before any attack is run, each residual is plotted on clean data and must be:

- centred near zero, with stable spread;
- **no larger during real storms than in calm weather**, after normalisation.

If a residual blows up in real storms it will generate false alarms exactly when the system is needed, and it is fixed or dropped. These plots go in the report.

## Detectors

Two detectors on the same residual vector, so the report compares interpretable statistics with a learned model.

### Detector S — statistical

1. **Per-residual tests.** A chi-square test on the normalised innovation for sudden change; a **CUSUM** on each residual for sustained small shifts.
2. **Joint distance.** Mahalanobis distance of the full residual vector from its clean-data distribution, using a robust covariance estimate; thresholded for a target false-alarm rate.
3. A reading is flagged if any fires; the firing test names the reason.

Strengths: no training on attacks, fully explainable ("contradicts satellite wave height by 3 standard deviations; wind–wave relation violated"), negligible memory and time. This is the detector that must work.

### Detector M — learned one-class model

Primary candidate: **Isolation Forest** on a short sliding window of residuals and quality-control flags, trained on **clean data only**. Alternatives to compare if time allows: one-class SVM; a small autoencoder scored by reconstruction error; a gradient-boosted regressor that predicts each variable from everything else, scored by its error.

Why one-class rather than a supervised classifier:

- Phase 2 scores a **held-out** attack. A classifier trained on our own injections learns our injection library, not attackers in general.
- Real networks have years of clean data and almost no labelled attacks.

A supervised model (random forest) is trained once as an **upper-bound reference only**, and tested on an injection type excluded from its training, to show the generalisation gap explicitly.

### Temporal decision

A single flagged reading is weak evidence. The sensor-level decision uses *k-of-n* voting over recent readings. This trades latency for false-alarm rate; the trade-off curve is reported and the operating point is chosen from it.

### Protecting the baselines

To resist slow ramps (E1) and poisoning (E8):

- models and baselines are fitted offline on a fixed clean period and versioned by hash;
- any online adaptation is frozen while a detector is firing and bounded relative to the fixed reference;
- the CUSUM on the cross-source residual has no adaptation at all — a slow ramp can outwait the Kalman filter, but it cannot outwait a comparison with an independent source.

## Fusion

```mermaid
flowchart TD
    A["Record received"] --> B{"L1: signature, sequence, registry valid?"}
    B -- "no" --> R["REJECT: discard, log, raise attack indicator"]
    B -- "yes" --> C{"Quality control passed?"}
    C -- "no" --> S1["SUSPECT: fault or crude injection"]
    C -- "yes" --> D{"L2: temporal, physical, fingerprint residuals normal?"}
    D -- "no" --> S2["SUSPECT: internal inconsistency"]
    D -- "yes" --> E{"L3: neighbours and satellite reference agree?"}
    E -- "no" --> S3["SUSPECT: contradicted by independent witnesses"]
    E -- "yes" --> OK["ACCEPT"]
    S1 --> Q{"Sustained?"}
    S2 --> Q
    S3 --> Q
    Q -- "yes" --> QU["QUARANTINE sensor, substitute from references"]
    Q -- "no" --> W["Keep watching"]
```

Rule-based fusion is chosen on purpose: every verdict carries a reason an operator and a jury can read. Detector M's score is fused as one more vote and is always logged.

Disagreement is resolved by weight of independent evidence: one sensor against several neighbours and a satellite reference means the sensor is suspect; several sensors against one coarse model field means the model is wrong and the storm is real.

## Response

| Situation | Action |
|---|---|
| Reading SUSPECT | Excluded from any decision that lowers a hazard level; still usable as a reason to raise one |
| Sensor quarantined | Value replaced by the neighbour and reference estimate, with its wider uncertainty; operator notified with the reason |
| Sensor silent | Excluded; treated as unknown, never as calm |
| Too few trusted sources for an area | Alert confidence set to DEGRADED; last trusted hazard level held |
| Sensor returns to agreement for a sustained period | Released from quarantine |

## Cost

Targets to be **measured, not assumed**:

- the Kalman filter and CUSUM hold a handful of numbers per variable per sensor;
- the neighbour and physics regressions are small linear or tree models;
- detector M is a small tree ensemble;
- one Ed25519 verification per record;
- reference data is the only heavy input, and only a small region around each sensor is loaded.

Measured time per reading, peak memory and model size are reported for each component in [05-evaluation-plan.md](05-evaluation-plan.md).
