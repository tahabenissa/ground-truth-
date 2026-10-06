# 04 — Signal processing and detection

Covers two rubric lines: **signal processing (15 pts)** and **detector design & evaluation (20 pts)**.

## Core idea

An injected signal comes from a **different transmitter, in a different place, through a different path** than the genuine one. Even when the attacker copies the waveform and framing exactly, the physical layer carries marks of that difference: level, frequency offset, timing, hardware imperfections, and the fact that the genuine signal is usually still there underneath. The receiver already estimates most of these quantities to demodulate; we keep them instead of throwing them away, and watch for change.

## Link model

### Transmit chain

```
envelope bytes -> CRC -> (simple FEC) -> scrambler -> QPSK mapper -> frame header insertion
               -> root-raised-cosine pulse shaping -> transmitter impairments -> IQ samples
```

| Parameter | Default | Note |
|---|---|---|
| Modulation | QPSK | Most robust DVB-S2 mode, common on maritime forward links |
| Pulse shape | Root raised cosine, roll-off 0.2 | |
| Oversampling | 4 samples per symbol | |
| Frame header | Known symbol sequence, DVB-S2-style | Used for frame sync and for several features |
| Pilots | Periodic known symbols | Phase tracking and feature estimation |
| FEC | Simple code or none, plus CRC | Declared simplification; compliant LDPC is not needed to study detection |

All values live in the scenario file, not in code.

### Transmitter fingerprint

Each transmitter is given its own fixed impairment set: carrier frequency offset, IQ gain and phase imbalance, DC offset, phase-noise level, sample-clock offset, amplifier non-linearity. The genuine hub has one set; the attacker's radio has another. This is what makes the simulated problem physically meaningful, and it is the parameter the evasion experiments manipulate.

### Channel

| Effect | Model |
|---|---|
| Thermal noise | Additive white Gaussian noise at a configurable Es/N0 |
| Frequency offset and drift | Constant plus slow drift (oscillators, residual Doppler) |
| Phase noise | Wiener process |
| Timing offset | Fractional delay, slow clock drift |
| Slow fading | Log-normal level variation with long correlation time (rain, antenna pointing) |
| Vessel motion | Slow periodic level and Doppler variation from roll and pitch |
| Interference | Optional adjacent-carrier leakage |

Fading and vessel motion matter because they are the **benign** causes of level change. A detector that fires on every rain fade is useless; the false-alarm rate is only meaningful if the clean channel is realistically unsteady.

### Attacker signal

The attack is added at IQ level: `received = genuine + attacker + noise`, with the attacker's own fingerprint, power offset, timing and frequency offset relative to the genuine carrier. This reproduces overshadowing properly: the genuine signal is still present underneath, which several features exploit.

### Receiver chain

```
IQ -> AGC -> matched filter -> timing recovery -> frame sync (header correlation)
   -> coarse + fine frequency correction -> phase tracking (pilots) -> QPSK demap -> (FEC) -> CRC -> bytes
```

**Validation gate:** before any security experiment, the measured bit-error rate versus Es/N0 must match the theoretical QPSK curve in pure noise within a small tolerance. This single plot is what makes the rest credible, and it goes in the report.

## Features

Computed once per received frame from quantities the receiver already has.

| Group | Feature | Why it separates genuine from injected |
|---|---|---|
| Level | Received power; estimated SNR (moment-based estimator) | Overshadowing needs more power; SNR jumps while the noise floor does not |
| Level dynamics | Frame-to-frame power change; AGC gain step | Benign fades are slow; a second transmitter switching on is abrupt |
| Frequency | Residual carrier frequency offset; its rate of change | Different oscillator and different geometry give a different offset |
| Timing | Symbol timing offset; clock drift estimate; frame arrival time versus expected | A second transmitter is not symbol-aligned with the hub |
| Phase | Phase-noise variance on pilots | Hardware-specific |
| Hardware | IQ gain imbalance; IQ phase imbalance; DC offset | Transmitter fingerprint |
| Constellation | Error-vector magnitude; higher-order cumulants (C40, C42) | Two superimposed QPSK signals distort the constellation in a characteristic way |
| Sync | Header correlation peak height; ratio of second-highest to highest peak; peak width | Two copies of the header at different delays produce a second peak |
| **Residual** | Power left after re-modulating the decoded frame and subtracting it from the received samples | For a single clean signal the residual is noise. During overshadowing the **genuine signal is left in the residual** |
| Residual structure | Header correlation run on the residual | Finds the buried genuine frame directly |

The two residual features are the strongest physically grounded indicators: they do not ask "does this signal look unusual" but "is there a second signal under the one I decoded". They are also the hardest to evade, because the attacker cannot remove the genuine signal, only bury it — and burying it deeper means transmitting more power, which the level features see.

Each feature gets a short figure in the report: its distribution on clean frames versus attacked frames.

## Detectors

Two detectors on the same features, so the report can compare interpretable statistics with a learned model.

### Detector S — statistical baseline

1. **Per-feature change detection.** An exponentially weighted moving average tracks each feature's slow baseline; a CUSUM statistic accumulates deviations and fires on a sustained shift.
2. **Joint distance.** Mahalanobis distance of the feature vector from the clean-traffic mean and covariance. Under clean conditions it approximately follows a chi-square distribution, which gives a principled threshold for a target false-alarm rate.
3. Frame is flagged if either fires.

Strengths: no training on attacks, explainable ("frequency offset shifted by X, residual power rose by Y"), almost free in memory and time. This is the detector that must work.

### Detector M — learned one-class model

Primary candidate: **Isolation Forest** on standardised features, trained on **clean frames only**. Alternatives to compare if time allows: one-class SVM, a small dense autoencoder scored by reconstruction error.

Why one-class rather than a supervised classifier:

- Phase 2 scores a **held-out** attack. A classifier trained on our own attack samples learns our attacker, not attackers in general.
- Real deployments have plenty of clean traffic and almost no labelled attacks.

A supervised model (random forest) is trained once as an **upper-bound reference only**, and tested on an attack type excluded from its training, to show the generalisation gap explicitly.

### Temporal smoothing

A frame-level flag is noisy. The alert-level decision uses *k-of-n* voting over recent frames. This trades a little latency for a much lower false-alarm rate, and the trade-off curve is reported.

### Baseline adaptation and poisoning

Baselines adapt slowly so they follow weather and antenna drift. To resist the low-and-slow attacker (E3) and baseline poisoning (E5):

- adaptation is frozen while any detector is firing;
- a long-term reference, set at commissioning, bounds how far the adaptive baseline may wander;
- the reference is only updated from frames that carried a TRUSTED message.

## Semantic plausibility layer (L3)

Operates on verified alert content, not on signals. Rule-based and deliberately simple.

| Check | Example |
|---|---|
| Kinematic continuity | A storm centre cannot move faster than a physical bound between consecutive bulletins |
| Rate of change | Severity cannot drop from extreme to none in one update cycle |
| Internal consistency | Hazard area, validity period and instruction agree with each other |
| Provenance consistency | Source product time is recent and matches the product cadence |
| Geographic relevance | Alert area actually concerns the vessel's region |
| Optional: local sensors | Barometric trend on board contradicts an "all clear" |

Limits are derived from the authentic EO data (observed distributions of storm motion and intensity change), which is where the remote-sensing expertise enters the detector.

## Fusion

```mermaid
flowchart TD
    A["Frame received"] --> B{"L1: signature, sequence, expiry valid?"}
    B -- "no" --> U["UNTRUSTED: block, log, raise link-attack indicator"]
    B -- "yes" --> C{"Chain continuous and heartbeat on time?"}
    C -- "no" --> D["DEGRADED: messages missing"]
    C -- "yes" --> E{"L2 signal detector normal?"}
    E -- "no" --> D2["DEGRADED: valid content, hostile link"]
    E -- "yes" --> F{"L3 content plausible?"}
    F -- "no" --> D3["DEGRADED: verify independently"]
    F -- "yes" --> T["TRUSTED"]
```

Rule-based fusion is chosen on purpose: every verdict comes with a reason a crew member and a jury can read. The signal detector's raw score is still logged for analysis.

For a legacy terminal with no cryptographic verification, L2 and L3 scores are the only evidence. That configuration is evaluated separately (it is the "detector only" row in the results) because it shows what signal analysis buys on its own.

## Cost on the receiver

Targets to be **measured, not assumed**:

- features reuse receiver estimates, so extra computation per frame is small;
- the residual feature costs one re-modulation and subtraction per frame;
- detector S holds a mean vector, a covariance matrix and a few running statistics;
- detector M is a small tree ensemble;
- signature verification is one Ed25519 verify per message.

Measured time per frame, peak memory and model size are reported for each component in [05-evaluation-plan.md](05-evaluation-plan.md).
