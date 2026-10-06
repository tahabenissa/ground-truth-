# 03 — Threat model

## Guiding question

> Can we determine whether a disaster observation received through a satellite communication chain is trustworthy?

## Segment under analysis

The **ground link** that delivers an EO-derived hazard product to a maritime VSAT terminal.

```mermaid
flowchart LR
    EO["EO data provider"] --> HS["Hazard service (origin)"]
    HS --> HUB["Teleport / hub"]
    HUB -- "uplink" --> SAT["GEO satellite (bent pipe)"]
    SAT -- "forward downlink, wide beam" --> ANT["Vessel antenna"]
    ANT --> MODEM["VSAT modem"]
    MODEM --> NET["Ship network"]
    NET --> BRIDGE["Bridge display / crew"]

    P1(["P1: RF attacker near the vessel"]) -.-> ANT
    P2(["P2: compromised hub, modem or ship network"]) -.-> HUB
    P2 -.-> MODEM
    P3(["P3: rogue uplink through the satellite"]) -.-> SAT
```

**Trust boundaries**

| Zone | Trust | Why |
|---|---|---|
| Hazard service and its trust anchor | Trusted | This is the origin we authenticate |
| Terrestrial backhaul, teleport, hub | Untrusted | Third-party infrastructure, reachable from the internet |
| Space segment and RF path | Untrusted | Open medium, wide beam, transparent transponder |
| VSAT modem and ship network | Untrusted | Commodity equipment, rarely patched |
| Verification module on the vessel | Trusted | The only vessel-side component we must trust; holds no secrets |

The design goal follows directly: trust must be established **end to end**, from the origin to the verification module, without relying on anything in between.

## Why this link is exposed

- **Broadcast over a huge footprint.** One geostationary beam covers a large part of an ocean basin; anyone inside it can receive the forward link with consumer equipment.
- **Weak or absent link-layer protection.** Published measurements have repeatedly found maritime and other VSAT traffic carried in clear.
- **Transparent transponders.** A bent-pipe satellite repeats whatever arrives in its uplink band; it does not authenticate the transmitter.
- **Isolated receivers.** A vessel far from the coast has no second network over which to cross-check a message, and the crew cannot phone the source.
- **High-consequence decisions.** Route and speed changes are made on this information.

## Assets and required properties

| Asset | Property | Failure means |
|---|---|---|
| Hazard alert content | Integrity | Crew acts on altered instructions |
| Alert origin | Authenticity / provenance | Crew trusts an impostor |
| Alert timing | Freshness, ordering | Yesterday's "all clear" accepted today |
| Alert delivery | Availability, **detectable absence** | Warning never arrives and nobody notices |
| Processing history | Auditability | Cannot trace an alert back to the observation that justified it |
| Root public key and replay state on the vessel | Integrity | Verification can be subverted |
| Signing keys at the origin | Confidentiality | Attacker issues valid alerts |

Confidentiality of the alert itself is **not** a goal: hazard information is public.

## Attacker profiles

| ID | Position | Capability | Knowledge | Cost |
|---|---|---|---|---|
| **P1** | Within radio range of the vessel (another boat, a drone, shore near a strait or port approach) | Receives the forward link; transmits on the downlink frequency with a software-defined radio; can overpower the genuine signal at the vessel antenna | Waveform and framing learned by passive reconnaissance; possibly knowledge of our defence | Low: commodity radio and antenna |
| **P2** | Inside the delivery infrastructure: hub, backhaul, modem firmware, or ship network | Reads, modifies, drops, delays and replays messages **as bytes**, upstream or downstream of the radio | Full protocol knowledge | Medium: requires an intrusion |
| **P3** | Anywhere in the satellite's uplink footprint | Transmits a rogue carrier to the satellite; the transponder relays it to every terminal in the beam | Carrier plan and waveform | High: large antenna and amplifier, easily noticed by the operator |

Mapping to the three sketches in the team's working diagram: sketch 1 "reconnaissance to injection" is P1; sketch 2 "corrupt data at the source" is P2; sketch 3 "attack via the satellite" is P3.

**Attacker knowledge levels** used in evaluation:

- **Black box:** knows the waveform, not the defence.
- **Grey box:** knows the defence design and features, not thresholds or the trained model.
- **White box:** knows everything except private keys.

**Assumed out of reach:** the offline root private key; breaking Ed25519 or SHA-256; physical tampering with the verification module.

## Attacks

| ID | Attack | Position | What happens | Impact |
|---|---|---|---|---|
| **A1** | **Forged alert injection** (overshadowing) | P1, P3 | Attacker transmits a well-formed frame carrying false content, stronger than the genuine signal; the receiver locks to it | Crew receives "no danger, continue" during a real storm |
| **A2** | **False alarm injection** | P1, P3 | Same mechanism, content is a fabricated hazard | Vessel diverted — toward danger, into an ambush, or simply at cost; erodes trust in the service |
| **A3** | **Modification in transit** | P2 | Bytes of a genuine alert altered (severity, area, instruction) | As A1, with no radio signature |
| **A4** | **Replay** | P1, P2 | A previously valid, genuinely signed message is re-sent later | Old "all clear" or old route advice accepted as current |
| **A5** | **Suppression** | P1 (jam or overshadow with junk), P2 (drop) | The genuine alert never reaches the crew | Crew sails on, believing no alert means no hazard |
| **A6** | **Selective delay / reordering** | P2 | Alert held back until it is too late, or an update delivered before the message it updates | Late reaction; inconsistent hazard picture |
| **A7** | **Downgrade** | P2 | Signature and provenance fields stripped so the message looks like a legacy unsigned alert | Verification silently skipped |
| **A8** | **Issuer key compromise** | P2 at the origin's online systems | Attacker signs arbitrary alerts with a stolen issuer key | Forgeries pass cryptographic checks |
| **A9** | **Rollback of vessel state** | P2 on the ship network or modem | Replay counter reset so old messages are accepted again | Enables A4 |

The motivating case from the idea — real message "severe storm, change route", attacker delivers "no danger" — is **A1 combined with A5**: the forgery only works if the genuine alert is also hidden.

### STRIDE view

| STRIDE | Attacks |
|---|---|
| Spoofing | A1, A2, A8 |
| Tampering | A3, A7, A9 |
| Repudiation | Origin denies an alert, or an attacker's alert cannot be attributed — addressed by signatures and the log |
| Information disclosure | Out of scope |
| Denial of service | A5, A6 |
| Elevation of privilege | A8, A9 |

## Evasion strategies

An informed attacker adapts to the defence. Each of these is an experiment in the evaluation.

| ID | Target layer | Strategy |
|---|---|---|
| **E1** | Signal detector | **Power matching:** inject just above the genuine signal instead of far above it |
| **E2** | Signal detector | **Impairment mimicry:** measure the genuine carrier's frequency offset, timing and level, and reproduce them |
| **E3** | Signal detector | **Low and slow:** ramp power up gradually so adaptive baselines drift with the attacker |
| **E4** | Signal detector | **Through-the-transponder injection (P3):** the rogue signal passes through the same satellite and inherits its downlink characteristics |
| **E5** | Signal detector | **Baseline poisoning:** be present while the detector is learning what "normal" looks like |
| **E6** | Provenance | **Replay inside the validity window,** before the genuine next message arrives |
| **E7** | Heartbeat | **Replay old heartbeats** to hide suppression |
| **E8** | Semantic check | **Plausible lie:** a forged alert that is physically consistent with recent history (needs A8 to be accepted) |
| **E9** | Fusion / crew | **Alarm fatigue:** provoke many false alarms so the crew disables or ignores the system |

## Controls

| Attack | L1 provenance | L1b heartbeat + chain | L2 signal detector | L3 semantic | Outcome |
|---|---|---|---|---|---|
| A1 forged injection | **Prevents** (bad signature) | Detects the missing genuine message | **Detects** second transmitter | — | Prevented and detected |
| A2 false alarm | **Prevents** | — | **Detects** | Detects if implausible | Prevented and detected |
| A3 modification | **Prevents** | — | Blind | — | Prevented |
| A4 replay | **Prevents** (sequence, expiry) | — | Detects if via RF | — | Prevented |
| A5 suppression | — | **Detects** within the heartbeat timeout | **Detects** jamming | — | Detected, not prevented |
| A6 delay / reorder | Detects reorder (sequence, chain) | **Detects** gaps | Blind | Detects stale content | Detected |
| A7 downgrade | **Prevents** (unsigned is never TRUSTED) | — | Blind | — | Prevented |
| A8 key compromise | Limited by short key validity and rotation | — | Detects only if injected by RF | **Detects** implausible content | Partially mitigated |
| A9 rollback | Atomic persistent state | Chain mismatch | — | — | Mitigated |

What each layer adds beyond the others:

- **Signatures alone** stop every forgery but say nothing about suppression, say nothing when a key is stolen, and give no warning that someone is actively transmitting at the vessel.
- **Signal detection alone** cannot stop a byte-level insider and can be evaded by a careful transmitter.
- **Semantic checks alone** cannot stop a plausible lie.

The layers fail in different places, which is the argument for having all three.

## Residual risk — stated honestly

- **Availability cannot be guaranteed.** A jammer denies service. We convert silent denial into detected denial; we do not restore the link.
- **A compromised origin signs lies.** If the hazard service itself or the root key is compromised, provenance verifies a false alert. Only the semantic layer and independent sources help.
- **Plausible, validly signed lies** (A8 + E8) pass every layer until the key is revoked.
- **A perfect mimic through the transponder** (E4 with E2) may defeat the signal detector. Signatures still hold.
- **Time manipulation.** If the vessel's clock is pushed far off, expiry checks weaken. Sequence numbers and the hash chain do not depend on time.
- **Human factors.** A crew that ignores a DEGRADED indication is outside what the system controls; the interface must make the indication hard to miss and rare enough to be believed.

## Out of scope

Attacks on the EO sensor or satellite platform itself; navigation-signal spoofing as an attack in its own right; confidentiality; physical attacks on the vessel; attacks on the return link from vessel to shore.

## Evidence the threat is real

Candidate references for the report. **Verify every title, author list, venue and year against the original before citing.**

- Pavur et al., "A Tale of Sea and Sky: On the Security of Maritime VSAT Communications", IEEE Symposium on Security and Privacy, 2020 — passive interception of maritime VSAT with low-cost equipment. Supports the reconnaissance step of P1.
- Bisping et al., "Wireless Signal Injection Attacks on VSAT Satellite Modems", USENIX Security, 2024 — injecting into the forward link of VSAT modems. Supports A1 and A2.
- Santamarta, "Last Call for SATCOM Security", Black Hat USA, 2018, and the earlier "A Wake-up Call for SATCOM Security", 2014 — vulnerabilities in satellite terminals including maritime ones. Supports P2.
- Willbold et al., "Space Odyssey: An Experimental Software Security Analysis of Satellites", IEEE Symposium on Security and Privacy, 2023 — firmware-level compromise in the space segment.
- The February 2022 KA-SAT incident, in which satellite modems were disabled at scale. Supports the realism of ground-segment and terminal compromise.
- Smailes et al., "Watch This Space: Securing Satellite Communication through Resilient Transmitter Fingerprinting", ACM CCS, 2023 — identifying satellite transmitters from signal characteristics. Supports the L2 approach.
- Public reporting and agency advisories on navigation interference affecting shipping — context for why crews already face untrustworthy signals.
