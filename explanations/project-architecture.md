# The architecture of our project, explained simply

> **Scope:** how our Track 2 system is built and why — the buoys, the three checks, the decision, the alert. It does not cover the schedule or the scoring; those are in `docs/`.
> **Prerequisites:** none for section 1. For section 2: what a digital signature is, and what "standard deviation" means.

---

## 1. The Simple Version

Out at sea there are buoys [floating machines that measure the waves, the wind and the air pressure]. Every few minutes each buoy sends its numbers to an office on shore. The office looks at the numbers and decides: is the sea dangerous or not? Then it sends a warning to the ships.

The problem: the office believes whatever numbers arrive. If someone changes the numbers, the office makes the wrong decision. A real storm with 6-metre waves can be made to look like a calm day with 1-metre waves. The office then tells the ship "no danger, continue". Nobody notices, because everything looks normal.

Our project is a guard that stands between the buoys and the office. Before any number is used, the guard asks three questions:

1. **Did this number really come from that buoy, and has nobody touched it on the way?** Each buoy puts a secret stamp on its numbers. Change one digit and the stamp no longer matches.
2. **Does the number make sense for this buoy?** Waves do not drop from 6 metres to 1 metre in ten minutes. Strong wind and a flat sea do not go together.
3. **Do the others agree?** The guard compares the buoy with the buoys near it and with what satellites see from space. One buoy saying "calm" while everyone else says "storm" is lying or broken.

If a number fails question 1, it is thrown away. If it fails question 2 or 3, it is marked suspicious and is not allowed to cancel a warning. If a buoy keeps giving suspicious numbers, the guard stops listening to it and uses its neighbours and the satellite instead.

What we actually build is a **computer program on a laptop**. There are no real buoys and no real attacker. We take real recorded buoy data from the internet, replay it as if it were arriving live, change some of it ourselves to play the attacker, and measure how often the guard catches us.

**The analogy:** Think of lighthouse keepers along a coast who send weather reports to a harbour office by letter. Each keeper seals the letter with a personal wax seal, so a letter changed on the road is easy to spot. But a keeper could be bribed and seal a false report himself, and the seal would still be perfect. So the harbour office also compares each letter with what that keeper wrote an hour ago, with the letters of the keepers next to him, and with what a pilot sees from a plane overhead. One keeper cannot fool all of them at once.

**In one sentence:** We sign every buoy measurement, then check it against its own past, against physics, against nearby buoys and against satellites, so that a false measurement cannot turn into a wrong warning for a ship.

---

## 2. The Professional Explanation

### 2.1 Definition

The system is a **defence-in-depth pipeline for in-situ sensor data**. It combines cryptographic provenance (origin, integrity and freshness of each reading) with residual-based anomaly detection (truthfulness of each reading), and a response policy that keeps untrusted data from lowering a hazard level.

The distinction that drives the whole design:

- **Integrity** — the reading was not changed after the sensor produced it. Cryptography guarantees this.
- **Truthfulness** — the reading reflects the real sea. Cryptography cannot guarantee this, because a compromised sensor signs false data with a valid key. Only comparison with independent evidence can.

### 2.2 How it actually works

The data moves through eight stages. Each exists for a reason.

| # | Stage | What it does | Why it is there |
|---|---|---|---|
| 1 | **Sensor node** | Measures, puts the values in a record with a sequence number, a timestamp and the hash of the previous record, and signs it with the buoy's own private key | Binds each reading to one device, one moment and one position in the stream |
| 2 | **Telemetry** | Carries the record to shore over a satellite link | Untrusted: anyone on this path can read, change, replay or drop messages |
| 3 | **Provenance verifier (layer L1)** | Checks the signature, that the buoy is enrolled, that the sequence number is new, that the hash chain is unbroken, and that the buoy is still reporting on schedule | Stops forgery, modification and replay outright; turns a silent buoy into a visible event |
| 4 | **Quality control and pre-processing** | Standard range, spike, rate-of-change and flat-line tests; places readings on a regular time grid | Removes ordinary sensor faults and crude manipulation cheaply |
| 5 | **Residual generator** | Computes, for each reading, how far it is from what was expected according to five independent sources of expectation | Converts "is this value true?" into numbers that are near zero when the sensor is honest — in calm weather and in storms alike |
| 6 | **Detectors** | A statistical detector (interpretable tests on the residuals) and a learned detector (a one-class model trained on clean data only) | Two views of the same evidence; the learned one is not trained on our own attacks, so it can catch attacks we did not think of |
| 7 | **Fusion and response** | Gives each reading a verdict and each buoy a state; quarantines a buoy that stays suspicious and substitutes an estimate from neighbours and satellite data | Turns scores into an action with a readable reason |
| 8 | **Hazard product and alert** | Computes the hazard level from accepted data only, signs the alert, and attaches which buoys were used and which were excluded | The ship, or an auditor later, can see what the warning was based on |

The five residuals of stage 5:

| Residual | Expectation comes from | Catches | Misses |
|---|---|---|---|
| Temporal | The buoy's own recent history (a Kalman filter prediction) | Sudden jumps, frozen values, spikes | Slow drifts |
| Physical | The relationships between the buoy's own variables (wind and waves, wave height and period, pressure and wind) | One variable changed without the others | All variables changed together consistently |
| Spatial | Nearby buoys, allowing for the time weather takes to travel between them | A single buoy that disagrees with its neighbours | Several neighbours changed together |
| Cross-source | Satellite measurements and weather-model fields at the buoy's position | A buoy that lies, even if its neighbours lie too | Changes smaller than the satellite's own uncertainty |
| Fingerprint | The buoy's own noise character and its archive of past data | Replayed old data; data that is "too clean" | A careful replay with fresh noise added |

Each residual has a blind spot, and the blind spots do not overlap. That is the argument for using all five.

Verdicts and states:

| Per reading | Condition | Effect |
|---|---|---|
| ACCEPT | L1 passes, residuals normal | Used |
| SUSPECT | L1 passes, a residual is abnormal | Cannot be used to lower a hazard; counted toward quarantine |
| REJECT | L1 fails | Discarded and logged |

| Per buoy | Condition | Effect |
|---|---|---|
| Trusted | Normal | Used |
| Quarantined | SUSPECT for a sustained period | Replaced by an estimate from neighbours and satellite |
| Silent | Stopped reporting | Excluded; treated as unknown, never as calm |

Two rules apply at the very end. **A hazard level may only be lowered by ACCEPTed readings from Trusted buoys.** And **an alert is marked TRUSTED or DEGRADED** depending on whether enough trusted sources agree.

### 2.3 Key terms

| Term | Meaning |
|---|---|
| In-situ sensor | An instrument that measures at the location itself, as opposed to a satellite measuring from orbit |
| Ground truth | The measurement taken as the reference for what is really happening |
| False-data injection | An attack that replaces true measurements with false ones while the system keeps running normally |
| Trust anchor | The thing every other check ultimately relies on; here an offline root key that certifies each buoy's key |
| Digital signature | A value computed from a message and a private key; anyone with the matching public key can check that the message is unchanged and came from the key's owner |
| Sequence number | A counter that goes up by one with each record; an old record sent again has an old number |
| Hash chain | Each record contains a fingerprint of the previous one, so a missing or reordered record is detectable |
| Provenance | The record of where data came from and what was done to it |
| Residual | Reported value minus expected value, divided by how much they normally differ |
| One-class model | A model that learns only what normal data looks like and flags anything unlike it |
| Quarantine | Temporarily excluding a sensor whose data cannot be trusted |
| Stealth budget | The largest change an attacker can make without any check firing |

### 2.4 Variants / types

**Where the attacker can stand**

| Position | Example | What stops it |
|---|---|---|
| At the sensor | Tampering with the buoy, or altering its software so it signs false values | Only the residual checks — the signature is valid |
| On the telemetry | Changing or replaying messages on the satellite link | The signature and the sequence number |
| In the data pipeline | Editing values in a database on shore | The signature, checked end to end, and the hash-chained log |

**How records are signed**

| Mode | Overhead | When to use |
|---|---|---|
| Full: every reading signed | 118 bytes per record | When the link can afford it |
| Compact: one signature per batch | Much less per reading | Small telemetry messages; tampering is caught only when the batch closes |

**Which detector**

| Detector | Strength | Weakness |
|---|---|---|
| Statistical | Explains its verdict; needs no training on attacks; almost free to run | Thresholds set per residual by hand or simple rules |
| Learned one-class | Picks up combinations of small deviations | Harder to explain; quality depends on how clean the training data is |

### 2.5 Trade-offs and limits

- **Good at:** attacks in transit and in the pipeline (prevented, not just detected); a single lying buoy in a region with neighbours and satellite coverage; hiding a storm, which requires a large change.
- **Bad at:** small, slow, physically consistent changes that stay inside the satellite's uncertainty. The system bounds how far an attacker can move the picture; it does not reduce that to zero.
- **Fails when:** most buoys in a region are compromised together, or a buoy is isolated with no neighbours and poor satellite coverage.
- **Does not tell you:** whether a wrong reading is an attack or a broken sensor. The response is the same either way.
- **Does not restore data:** a blocked buoy is detected and worked around, not brought back.
- **Cost:** extra bytes on a link where bytes are scarce, and a dependency on external satellite and model data being available.

---

## 3. Examples

### Example 1 - Basic: the stamp on a reading

This is check 1 on its own: a buoy signs a reading, and a changed reading no longer passes. It needs the `cryptography` package (`pip install cryptography`).

```python
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

# The buoy creates its key pair once. The private key never leaves the buoy.
buoy_private_key = Ed25519PrivateKey.generate()
buoy_public_key = buoy_private_key.public_key()   # registered on shore

# The buoy measures, then signs.
reading = b"buoy=17;seq=1041;wave_m=5.8;wind_ms=24"
signature = buoy_private_key.sign(reading)
print("signature length in bytes:", len(signature))

# On shore: the genuine reading passes.
buoy_public_key.verify(signature, reading)
print("genuine reading  -> accepted")

# An attacker changes 5.8 m to 0.9 m on the way.
tampered = b"buoy=17;seq=1041;wave_m=0.9;wind_ms=24"
try:
    buoy_public_key.verify(signature, tampered)
    print("tampered reading -> accepted")
except InvalidSignature:
    print("tampered reading -> rejected")
```

Output:

```
signature length in bytes: 64
genuine reading  -> accepted
tampered reading -> rejected
```

**What happens:**

1. The buoy makes two keys. The private one stays on the buoy; the public one is given to the shore.
2. `sign` produces 64 bytes that depend on every byte of the reading and on the private key.
3. `verify` on the unchanged reading succeeds silently.
4. The attacker changes `5.8` to `0.9`. The attacker does not have the private key, so cannot produce a new matching signature. `verify` raises `InvalidSignature` and the reading is rejected.

The 64 bytes are the main part of the 118-byte overhead per record.

### Example 2 - Realistic: one storm, four messages

A storm is in progress. Two neighbouring buoys report 5.4 m and 6.0 m. The satellite estimate at our buoy is 5.5 m. Four different messages arrive claiming to be reading number 1041 from buoy 17. This script uses only the Python standard library.

```python
LAST_ACCEPTED_SEQ = 1040      # the shore remembers the last number it accepted
SPREAD_M = 0.6                # how much a healthy buoy normally differs from its witnesses
LIMIT = 3.0                   # more than 3 spreads away = suspicious


def check(name, seq, signature_ok, wave_m, neighbours_m, satellite_m):
    # Check 1: is it really from the buoy, unchanged?
    if not signature_ok:
        return f"{name}: REJECT (signature does not match)"
    # Check 1 again: is it new, or an old message sent again?
    if seq <= LAST_ACCEPTED_SEQ:
        return f"{name}: REJECT (old message replayed, seq {seq})"
    # Checks 2 and 3: does it agree with the witnesses?
    neighbour_average = sum(neighbours_m) / len(neighbours_m)
    expected = (neighbour_average + satellite_m) / 2
    residual = (wave_m - expected) / SPREAD_M
    if abs(residual) > LIMIT:
        return f"{name}: SUSPECT (expected {expected:.1f} m, got {wave_m} m, residual {residual:.2f})"
    return f"{name}: ACCEPT (expected {expected:.1f} m, got {wave_m} m, residual {residual:.2f})"


storm_neighbours = [5.4, 6.0]   # two nearby buoys, in metres
storm_satellite = 5.5           # satellite estimate at the buoy, in metres

print(check("A genuine storm reading  ", 1041, True, 5.8, storm_neighbours, storm_satellite))
print(check("B changed on the link    ", 1041, False, 0.9, storm_neighbours, storm_satellite))
print(check("C old calm data replayed ", 1012, True, 0.9, storm_neighbours, storm_satellite))
print(check("D hacked buoy signs a lie", 1041, True, 0.9, storm_neighbours, storm_satellite))

# The trap: a detector that only knows "normal" for this buoy.
normal_wave_m, normal_spread_m = 1.5, 0.5
naive_score = (5.8 - normal_wave_m) / normal_spread_m
print(f"Naive detector on the genuine storm: score {naive_score:.1f} -> flags the real storm as an attack")
```

Output:

```
A genuine storm reading  : ACCEPT (expected 5.6 m, got 5.8 m, residual 0.33)
B changed on the link    : REJECT (signature does not match)
C old calm data replayed : REJECT (old message replayed, seq 1012)
D hacked buoy signs a lie: SUSPECT (expected 5.6 m, got 0.9 m, residual -7.83)
Naive detector on the genuine storm: score 8.6 -> flags the real storm as an attack
```

**What happens:**

- **A** is the true reading. Expected value: neighbour average $(5.4 + 6.0)/2 = 5.7$, combined with the satellite $(5.7 + 5.5)/2 = 5.6$ m. Residual: $(5.8 - 5.6)/0.6 = 0.33$. Well inside the limit of 3. Accepted, even though 5.8 m is an extreme value.
- **B** was changed on the satellite link. The signature fails. Rejected before anyone looks at the value.
- **C** is a genuine, correctly signed reading from last week (number 1012) sent again. The signature is fine but the number is old. Rejected.
- **D** is the hard case: the buoy itself is compromised and signs 0.9 m with a fresh number. Check 1 passes. Residual: $(0.9 - 5.6)/0.6 = -7.83$. Far outside the limit. Marked SUSPECT, so it cannot cancel the storm warning.

This is the architecture in miniature: B and C are stopped by the stamp, D is stopped by the witnesses. The real system uses five residuals instead of one and a smarter prediction than a plain average, but the logic is the same.

### Example 3 - Edge case or common trap: the storm that looks like an attack

The last line of the script above shows the mistake most first attempts make.

A simple anomaly detector learns what is normal for this buoy: waves of about 1.5 m, varying by about 0.5 m. Then the real storm arrives and the buoy honestly reports 5.8 m.

$$\text{score} = \frac{5.8 - 1.5}{0.5} = 8.6$$

A score of 8.6 is a huge anomaly. The detector raises an alarm and throws away the reading — **the true reading, during the storm, which is exactly when it is needed.**

The same true reading in our design gets a residual of 0.33 and is accepted.

**Why:** the simple detector asks "is this value unusual?". A storm is unusual, so the answer is yes. Our design asks "does this value disagree with the other evidence?". In a real storm everything agrees, so the answer is no. In an attack, one buoy disagrees, so the answer is yes.

Compare the two cases side by side:

| Reading | Unusual value? | Disagrees with witnesses? | Naive detector | Our design |
|---|---|---|---|---|
| 5.8 m in a real storm (true) | Yes | No | False alarm | Accept |
| 0.9 m in a real storm (false) | **No** — 0.9 m is a perfectly normal value | Yes | **Misses it** | Suspect |

The naive detector gets both wrong. It rejects the truth and accepts the lie.

---

## 4. Common Mistakes

| Mistake | Why it happens | Correct approach |
|---|---|---|
| "If we sign the data, we are done" | Signatures feel like complete protection | A signature proves who sent it and that it was not changed. It does not prove it is true. A hacked buoy signs lies perfectly |
| Flagging extreme values | Anomaly detection is usually taught as "find the outliers" | Detect disagreement between independent sources, not extremes |
| Training the detector on our own attacks | It gives excellent scores quickly | The jury tests with an attack we have not seen. Train on clean data only |
| Treating a silent buoy as "no danger" | No data looks like nothing happening | A silent buoy is unknown. It lowers confidence; it never lowers the hazard |
| Thinking we need real buoys or radio equipment | "Sensor" and "satellite" sound like hardware | Everything is a program on a laptop using recorded public data |
| Calling a detected reading "an attack" | We built it to find attacks | The system knows the reading is wrong, not why. Broken sensors look the same |
| Trusting the satellite reference blindly | It is the "independent" source | Some reference products already include buoy data, so check which are truly independent |
| Claiming the defence is perfect | It sounds stronger | Small slow changes get through. Measure how small, and say so |

---

## 5. Summary

**The core idea:** A warning is only as trustworthy as the measurements behind it. We make each buoy sign its measurements so nobody can change them on the way, and we compare each measurement with its own history, with physics, with neighbouring buoys and with satellites, so a buoy that lies stands out. Suspicious data can make the system more careful but can never make it less careful.

**Cheat sheet:**

| Question | Answer |
|---|---|
| What is it? | A guard between ocean sensors and the service that warns ships |
| Why does it exist? | Because false measurements produce wrong warnings, silently |
| What are the three checks? | Is it from the buoy and unchanged? Does it make sense on its own? Do the others agree? |
| What stops an attacker on the link? | The signature and the sequence number |
| What stops a hacked buoy? | The comparison with neighbours and satellites |
| What do we actually build? | A Python program that replays real buoy data, injects attacks, and measures detection |
| Biggest gotcha? | A real storm looks like an anomaly. Detect disagreement, not extremes |

**Test yourself:**

1. An attacker changes a wave height on the satellite link. Which check stops it, and why can the attacker not fix the signature?
2. A buoy's software is hacked and it signs a false calm reading. Why does check 1 pass, and what catches it?
3. A buoy honestly reports 6 m waves in a real storm. Why does our system accept it when a simple outlier detector would reject it?
4. A buoy stops sending data during a storm. What does the system do, and what must it never do?
5. Name one attack this system cannot catch, and explain why.

<details>
<summary>Answers</summary>

1. The signature check. The signature depends on every byte of the reading and on the buoy's private key, which never leaves the buoy. Without that key the attacker cannot produce a signature that matches the changed reading.
2. Check 1 passes because the hacked buoy uses its real key, so the signature is valid and the sequence number is fresh. The residual checks catch it: a calm reading contradicts the neighbouring buoys and the satellite, and usually the buoy's own recent history too.
3. Because we do not ask whether the value is unusual; we ask whether it disagrees with the other evidence. In a real storm the neighbours and the satellite also show high waves, so the residual is small.
4. It marks the buoy as silent, excludes it, lowers the confidence of the alert, and relies on neighbours and satellite data. It must never treat the silence as calm conditions or use it as a reason to lower the hazard level.
5. A small, slow change that respects the physics between variables and stays within the satellite's uncertainty. Every residual stays inside its normal range, so nothing fires. Also acceptable: a coordinated attack on most buoys in a region, because the neighbours no longer act as independent witnesses.

</details>

**Go deeper:**

- `docs/02-architecture.md` — the full design, record format and verification steps.
- `docs/03-threat-model.md` — the twelve injection attacks and ten evasion strategies.
- `docs/04-signal-processing-and-detection.md` — how each residual is computed.
- Kalman filter innovations and CUSUM change detection — the two statistical tools behind the temporal residual and the statistical detector.
