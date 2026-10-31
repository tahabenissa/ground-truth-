# Compromise probability, trust score, responses and the with/without comparison

Step 4 turns the detector outputs into what the track asks for ("a compromise probability or gradual trust score, driving four graded responses") and measures the effect on a decision. Reproduce with:

```powershell
.\.venv\Scripts\python.exe scripts\run_trust.py            # full grid, about 15 minutes
.\.venv\Scripts\python.exe scripts\run_trust.py --quick    # 20 scenarios per site
```

**Code**

| File | Role |
|---|---|
| `src/sensorguard/detect/fusion.py` | compromise probability |
| `src/sensorguard/detect/trust_score.py` | trust and bands |
| `src/sensorguard/response/policy.py` | the four responses |
| `src/sensorguard/product/water_balance.py` | decision product |
| `src/sensorguard/eval/trust_eval.py` | evaluation |
| `config/trust.yaml` | every setting |

Results: `results/eval/trust/summary.md`.

```
residuals ─► detector S, detector M ─► daily features ─► compromise probability p
           ─► trust (falls fast, recovers slowly) ─► band: trusted / de-weighted / quarantined
           ─► responses: de-weight, verification request, quarantine, alert
           ─► series used downstream ─► 30-day water balance ─► decision level
```

---

## 1. Compromise probability (`fusion.py`)

The detectors speak different units: a CUSUM sum, a squared distance, a copy distance, an LOF score. Each day they become nine features, all **causal** (that day and earlier only):

| Feature | Meaning |
|---|---|
| `cusum_ratio` | CUSUM statistic / its threshold (1 = at the alarm level) |
| `cusum_recent` | CUSUM alarms in the last 30 days: a lasting attack keeps re-alarming |
| `maha_log` | log(1 + Mahalanobis d² / threshold): one unusual day |
| `replay_log` | log(tolerance / copy distance): above 0 when today's week copies an earlier one |
| `trend_ratio` | trend \|z\| / its threshold |
| `gap7`, `gap30` | largest \|7-day\| and \|30-day\| mean standardized residual over temperature, humidity, wind and solar, divided by the same station's 95th percentile on its training years. A drift is invisible day by day but clear as a monthly average. Without the per-station scale, the feature quarantined 47 clean FAWN days, whose month-long gaps are naturally larger (95th percentile 1.68 σ against about 1.03 σ elsewhere). |
| `m_flag`, `m_recent` | detector M alarm today, and in the last 30 days |

A **logistic regression** maps them to the probability that the day is attacked. It is fitted by maximum likelihood on labelled runs (attacked days = 1, all other days = 0). Its coefficients are readable and are reported per fit.

**Leave one site out.** The model applied at a site is fitted on the attacked and clean runs of the **two other sites** only. Every probability at a site comes from a model that never saw that site, which is what the hidden final-test site will be.

**Calibration** is checked on the held-out sites:
- a **reliability table**: of the days scored near 0.3, about 30 % should really be attacked;
- the **Brier score**, against the no-skill score of always predicting the base rate;
- ROC-AUC.

The probability is relative to the share of attacked days in the evaluation runs (about 15 %). A deployment where attacks are rarer shifts it with `fusion.prior_shift` (Bayes on the odds); the trust bands below are set on the same scale.

## 2. Trust score (`trust_score.py`)

Each day:

```
risk_t = risk_{t-1} + a · (p_t − risk_{t-1})        trust_t = 1 − risk_t
a = 0.5  if p_t > risk_{t-1}   (bad evidence: trust falls fast)
a = 0.05 otherwise             (good evidence: trust recovers slowly)
```

One day at p = 0.9 takes trust from 1 to 0.55. Half of the lost trust comes back only after about 14 quiet days. The asymmetry is deliberate:
- one calm day cannot restore a station that has just been caught;
- an attacker cannot reset trust by pausing for a day.

**Bands, set on data and frozen.** The limits are quantiles of the trust reached on **clean** days of the fitting sites:

| Band | Limit |
|---|---|
| **de-weighted** | trust below the level clean days go under 5 % of the time |
| **quarantined** | trust below the level clean days go under 0.5 % of the time |

The cost on honest stations is therefore fixed before any attack result is seen. Quarantine has **hysteresis**: a station is released only when trust climbs back above the de-weight limit.

## 3. The four responses (`policy.py`)

| Response | When | What happens |
|---|---|---|
| **De-weighting** | band de-weighted | value used = w · station + (1 − w) · calibrated reference. w falls linearly from 1 to 0 across the band |
| **Verification request** | de-weighted and trust still falling | ask for independent evidence: the next clear Sentinel-2 view, a neighbouring station, a technician. At most once every 14 days |
| **Quarantine** | band quarantined | w = 0: the implicated variables are replaced by the calibrated reference |
| **Alert** | on entering quarantine | the operator gets the reason: the feature that contributed most to the probability, plus the variable, direction, type and estimated onset of the CUSUM episode |

**Calibrated reference.** NASA POWER moved to the station's scale with the per-season calibration offsets: POWER + offset, or the inverse of the log ratio for wind.

**Only implicated variables are replaced.** A first version replaced the whole record in quarantine, rain included. Measured on 60 runs, that made decisions **worse**: wrong-decision days went from 14 % to 33 %. Rain is where a point gauge and a 50 km grid differ most, so substituting POWER's rain changes the 30-day water balance by itself. A variable is now implicated when its standardized residual against NASA POWER has a 14-day mean beyond 1 σ. A detected replay implicates the whole record, since the whole record was copied. Rain is never replaced otherwise. The official attacks do not touch it and detector S does not monitor it.

**Product confidence.** A decision is issued as **TRUSTED** only if the station was trusted on every day of the 30-day window behind it. Otherwise it is **DEGRADED** (pending verification).

## 4. Decision product (`water_balance.py`)

Irrigation advice, drought classes and index-insurance triggers are all thresholds on a water balance. The product is:

- **ET0**, the FAO-56 Penman-Monteith reference evapotranspiration, computed daily from temperature, humidity, wind and solar radiation.
- **B**, the 30-day water balance: B = Σ(rain − ET0).
- **The decision level**, per site and calendar month, from the clean training years:

| Level | Condition | Meaning |
|---|---|---|
| 0 | B ≥ 30th percentile | normal |
| 1 | B below the 30th percentile | dry, irrigation advised |
| 2 | B below the 10th percentile | severe drought, insurance trigger |

**Why an attacker cares.** +12 % on temperature or solar radiation raises ET0, makes the balance look drier, and can trigger a payout or an irrigation order.

**Stated simplifications:**
- only the daily mean temperature is available (FAO-56 prefers the daily maximum and minimum);
- wind is used as measured, with no height correction;
- soil heat flux is 0 for daily steps;
- elevation is 0 m.

These do not bias the with/without comparison, because truth, C0 and C4 all go through the same formula.

## 5. With and without (`trust_eval.py`)

For every attacked run, three decision series are compared over the attack and the 30 days after it (the 30-day balance keeps the attack in it that long):

| Series | Built from |
|---|---|
| **truth** | the clean station series |
| **C0, no defence** | the attacked series |
| **C4, full system** | the attacked series after de-weighting and quarantine |

**Metrics:**
- **Wrong-decision episode:** at least one day in the window where the level differs from the truth.
- **Wrong days:** the share of days in the window where it differs.
- **Wrong and issued as TRUSTED:** a wrong decision that the system issued without any warning. This is the attacker's real win. A wrong decision issued as DEGRADED has already been flagged for verification.

**Cost on honest stations,** from the clean 2024 run of each held-out site:
- de-weighted days;
- quarantine days and quarantines per year;
- verification requests per year;
- decision days that the defence itself changed.

At P1 (file mode), provenance alone (configuration C2) changes nothing, because the station signs its own false values. So C2 = C0 here, and the comparison that matters is C0 against C4.

---

## 6. Results

The same 756 attacked runs as the detection evaluation, plus the clean 2024 run of each site, leave one site out. Run time 12 min. All tables: `results/eval/trust/summary.md`. Every run: `results/eval/trust/runs.csv`.

### 6.1 The compromise probability is calibrated on sites it never saw

| Held-out site | Brier | Brier, no skill | ROC-AUC (per day) |
|---|---|---|---|
| AZMET | 0.133 | 0.162 | 0.74 |
| FAWN | 0.138 | 0.162 | 0.70 |
| Kansas | 0.139 | 0.162 | 0.68 |

Reliability, all held-out days (277,794 days):

| Probability bin | Mean probability | Share really attacked |
|---|---|---|
| 0.0–0.1 | 0.08 | 0.11 |
| 0.1–0.2 | 0.14 | 0.14 |
| 0.2–0.3 | 0.24 | 0.22 |
| 0.3–0.4 | 0.34 | 0.32 |
| 0.4–0.5 | 0.45 | 0.45 |
| 0.5–0.6 | 0.55 | 0.56 |
| 0.6–0.7 | 0.65 | 0.68 |
| 0.7–0.8 | 0.74 | 0.64 |
| 0.8–0.9 | 0.85 | 0.87 |
| 0.9–1.0 | 0.96 | 0.93 |

- **"0.3 means 30 %"** holds within a few points in every bin but one. The model was fitted on the two other sites, so this is calibration on unseen sites.
- **The per-day AUC of 0.70 is modest.** It counts every attacked day, including the first days of an attack before any evidence has built up, and the many small attacks (the "12 % of std" reading, humidity, wind) that are invisible in the data (docs/evaluation.md section 5.3). The probability is honest about those days: it stays low.
- **What the fusion learned** (coefficients similar on all three fits): a lasting CUSUM offset (`cusum_ratio` 1.1–1.8, `cusum_recent` 0.5–0.8), an unusual day (`maha_log` 0.9–1.7) and a detector M alarm (`m_flag` 1.4–1.5) all raise the probability. The trend feature gets a **negative** weight (−0.3 to −0.8). Once CUSUM is known, a high trend score mostly marks natural wandering, so the model discounts it.

### 6.2 Cost on honest stations (clean 2024)

| Site | De-weighted days | Quarantine days / year | Quarantines / year | Verification requests / year | Decision days changed by the defence |
|---|---|---|---|---|---|
| AZMET | 0.3 % | 11 | 1 | 1 | 0 % |
| FAWN | 0.5 % | 7 | 1 | 1 | 1.7 % |
| Kansas | 13.7 % | 0 | 0 | 5 | 0.6 % |

Each honest station is quarantined about once a year, for one to two weeks. Kansas instead spends 14 % of its days slightly de-weighted. The defence itself almost never changes an honest station's decision (at most 1.7 % of days, at FAWN).

### 6.3 Responses during the attack

| Attack | "12 %" of | De-weighted | Median days | Quarantined (+ alert) | Median days |
|---|---|---|---|---|---|
| 7-day replay | — | 94 % | 0 | **94 %** | **1** |
| 12 % step | range | 86 % | 6 | 76 % | 7 |
| 12 % step | value | 72 % | 9 | 60 % | 12.5 |
| 12 % step | std | 42 % | 17 | 27 % | 25 |
| drift to 15 % | range | 91 % | 24 | 85 % | 33 |
| drift to 15 % | value | 85 % | 31 | 76 % | 38 |
| drift to 15 % | std | 57 % | 36 | 37 % | 50 |

(Each cell counts episodes where the station reached that band during the attack while the clean run of the same site did not on those days.)

- A replay is quarantined the day after it starts.
- A 12 % step is quarantined within 1–2 weeks when it is large compared with the natural disagreement (value or range reading).
- A drift is quarantined after about a month, once it has grown.
- The "12 % of std" attacks mostly escape, as in the detection results.

**Per variable:** temperature and solar attacks are quarantined in 71–86 % of runs; humidity and wind in 33–52 %.

### 6.4 Decisions with and without the defence

Share of the decision window (attack + 30 days) where the decision level is wrong:

| Attack | "12 %" of | C0, no defence | C4, full system | Reduction |
|---|---|---|---|---|
| replay | — | 16.1 % | 11.6 % | −28 % |
| step | range | 10.5 % | 5.9 % | **−44 %** |
| step | value | 6.1 % | 4.7 % | −23 % |
| step | std | 2.4 % | 3.1 % | +29 % |
| drift | range | 11.0 % | 5.6 % | **−49 %** |
| drift | value | 7.3 % | 4.8 % | −34 % |
| drift | std | 2.5 % | 3.2 % | +29 % |
| **all** | | **7.1 %** | **4.9 %** | **−31 %** |

**The wrong decisions an attacker wants are the silent ones.** Without the defence, nothing warns the user, so every wrong decision is issued as if it were sound. 599 of the 756 attacks changed the decision on at least one day without defence. With the full system:

| Attack | Attacks that changed the decision (C0) | Still wrong at some point (C4) | Wrong **and issued as TRUSTED** (C4) |
|---|---|---|---|
| replay | 21 | 86 % | **0 %** |
| step, range | 82 | 90 % | **28 %** |
| step, value | 76 | 87 % | 45 % |
| step, std | 65 | 97 % | 66 % |
| drift, range | 129 | 91 % | 45 % |
| drift, value | 127 | 91 % | 51 % |
| drift, std | 99 | 99 % | 64 % |

Reading:

1. **Most attacks still produce at least one wrong day.** A decision can flip in the first days of an attack, before the evidence is strong enough to act on (step latency 6–12 days, drift 24–38 days). Daily data and a 12 % change set that floor. No defence that avoids false alarms on honest stations can act on the first day.
2. **The defence cuts wrong-decision days by 31 % overall, and by 44–49 % for steps and drifts by range.** Quarantine replaces the implicated variable by the calibrated reference, so the decision comes back towards the truth.
3. **The bigger gain is that wrong decisions stop being silent.** For replays, no wrong decision was ever issued as TRUSTED. For 12 % steps by range, 72 % of the harmful attacks were either corrected or flagged DEGRADED (pending verification). Overall, 52 % of the harmful attacks (and 59 % outside the "of std" reading) never produced a silent wrong decision.
4. **For the smallest attacks ("12 % of std"), the defence slightly increases wrong days (2.4 → 3.1 %).** These attacks are rarely detected (section 6.3), but they push the station a little closer to its thresholds. The resulting partial de-weighting, and substitution by a reference that is itself off by about 1 σ, can move a decision that was close to a level boundary. This is reported, not tuned away. Making de-weighting require a larger probability is the obvious next trial; it trades against latency on the large attacks.

### 6.5 Example: what the operator sees

AZMET, +12 % temperature step from 15 April 2024 (`results/eval/trust/example_*.csv`):

| Date | Action | Trust | Reason given |
|---|---|---|---|
| 9 Apr | quarantine + alert | 0.45 | learned detector M alarm; solar up, step since about 9 Mar |
| 21 Apr | release | 0.62 | agrees with its context again |
| 25 May | verification request | 0.61 | lasting offset against NASA POWER (CUSUM); temp_c up, step since about 12 Apr |
| 8 Jun | verification request | 0.54 | unusual combination of variables; temp_c up, step since about 8 May |

The 9 April quarantine is the site's **one natural false quarantine of 2024**. It is in the clean run too, and it ends before the attack starts. The attack itself is caught as a temperature offset with an estimated onset of 12 April (3 days before the true one). It stays in the de-weighted band with two verification requests and does not reach quarantine. Every action carries a reason an operator can check.

### 6.6 Headline for the report

- The compromise probability is **calibrated on sites it never saw**: of days scored 0.3, 32 % are attacked; of days scored 0.9–1.0, 93 % are.
- The four responses fire in a graded way. A replay is quarantined the day after it starts; a 12 % step (value or range reading) within 1–2 weeks in 60–76 % of runs; a drift to 15 % after about a month in 76–85 %.
- An honest station is quarantined about once a year, and the defence changes at most 1.7 % of its decision days.
- **With the defence, wrong-decision days fall by 31 % overall (up to 49 %), and replays never produce a wrong decision issued as trusted.** The attacks below about 0.7 σ of the station-to-reference difference are not stopped, and the report says so.
