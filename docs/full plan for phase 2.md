# Full plan for Phase 2

**Project:** SensorGuard, TSYP14 Technical Challenge, Track 2 (False Data Injection)
**Team:** Taha Ben Issa, Mayssa Ben Amar, Emna Ammar, Samar Jbili
**Written:** Monday 23 November 2026
**We submit:** Thursday 10 December 2026 (official deadline: Friday 11 December)
**Time left:** 18 days, counting today and the submission day

> This is a plan. Nothing in it has been built yet.
> Tick each box when its "Done when" is true, not when the work feels finished.

---

## 1. The plan on one page

We have two jobs, and we must do both at the same time.

| Job | What it means | Points |
|---|---|---|
| **A. The live system** | Sensors in containers, base station, dashboards, attacks on stage | Prototype 20 + security 15 + part of metrics and pitch |
| **B. Win on the hidden test** | Detect the jury's attacks on a site we have never seen, with few false alarms | Hidden test 20 + detection 15 + **both tie-breaks** |

A beautiful demo alone does not win a tie. The first tie-break is the hidden attack score, and the second is the false-alarm rate.

### The route

```
Mon 23 Nov   STAGE 0   Prepare: team, tools, repo, questions to organizers
             │
Fri 27 Nov   GATE 1 ── Start a container → green. Stop it → gray.
             │
Mon 30 Nov   GATE 2 ── One full year flows signed, live score = file score.
             │
Thu 3 Dec    GATE 3 ── Full demo with all attacks on one PC. Neighbour gain measured.
             │
Sat 5 Dec    GATE 4 ── Demo runs on the final servers, tested on real phones.
             │
Mon 7 Dec    GATE 5 ── FEATURE FREEZE. From here, only bug fixes.
             │
Wed 9 Dec    GATE 6 ── Works from a clean clone. Pitch and video ready.
             │
Thu 10 Dec   GATE 7 ── SUBMITTED. Friday 11 stays free as an emergency day.
```

### Who owns what

Write your name next to your role at the first meeting.

| Role                                        | Name         | Owns                                                                     |
| ------------------------------------------- | ------------ | ------------------------------------------------------------------------ |
| **Member 1**: data, Sentinel-2, integration | ____________ | Station data, Sentinel-2, Docker Compose, README, submission             |
| **Member 2**: processing, response, product | ____________ | Both dashboards, cold start, farm decision view                          |
| **Member 3**: trust, attacks, network       | ____________ | Sensor, proxy, gate, ledger, attacks, servers, security, evasion         |
| **Member 4**: detection, evaluation         | ____________ | Live scorer, models per station, neighbours, false alarms, final numbers |
| **Everyone**                                |              | Pitch, rehearsals, questions and answers                                 |

---

## 2. Where we start

| Part | State today |
|---|---|
| Signatures, certificates, record format, verifier, ledger logic | **Exists**, in memory only |
| Step, drift and replay formulas | **Exists**, works on a whole file |
| Detectors S and M, fusion, trust, 4 responses, water balance | **Exists**, works on a whole file |
| File mode for any station (`assess.py`) | **Exists**, needs a clean start |
| Data for Manhattan group 2021–2024 | **Exists**, cached, not committed |
| Sensor program, link, Sentinel-2 | **Empty files** |
| Web server, dashboards, Docker files | **Do not exist** |
| Neighbour check | **Measured only** (natural gaps), not in the detector |
| Rain monitoring | **Missing**: detector S does not watch rain |

**Phase 1 results we must beat or at least keep:**

- 100 % of replays caught on day 1
- 90–94 % of steps and drifts caught (12 % of the range), 70–81 % (12 % of the value)
- About 4.7 false alarms per station-year (detector S)
- Wrong farm decisions: 7.1 % → 4.9 % of days

---

## 3. Decisions already made

Do not reopen these unless a gate fails.

1. **Sensors are Docker containers**, one per station, not VMs.
2. **Five stations:** Manhattan, Rocky Ford, Ashland Bottoms, Rock Springs, Clay. Konza Prairie is our cold-start test.
3. **All intelligence stays on the base station.** The sensor only reads, signs and sends.
4. **Green means alive and trusted. Gray means offline.** Orange is suspicious, red is quarantined.
5. **The attacker page is private.** You choose: in the middle (P2), hack the sensor (P1), or in the server (P3).
6. **The proxy attacks before HTTPS**, so our own signature is what catches it.
7. **The detector is never told about an attack.** The truth goes to a separate log.
8. **Stack:** Python, FastAPI, Server-Sent Events, SQLite, Docker Compose, Caddy, plain HTML, one small chart library.
9. **All reference data is cached.** The demo never depends on NASA's website.

### Working rules

- **Work on branches and merge often.** Never leave `main` broken.
- **All tests must pass before each merge.** Every new part gets its own tests.
- **Never commit** keys, `.env`, passwords or server addresses.
- **Never claim a number we did not measure.** Every number in the pitch points to a results file.
- **Never tune on a held-out site.** Once a site has been used for a rehearsal, it is no longer held out.
- **A short team check every evening:** what I finished, what blocks me, what I do tomorrow.

---

## 4. Stage 0: Prepare (Mon 23 – Tue 24 Nov)

### 0.1 Team meeting (all, Monday)

- [ ] Assign the four roles and write the names above.
- [ ] Choose who presents and who controls the laptop.
- [ ] Read `phase2-live-demo-architecture.pdf`, sections 1 and 2.
- [ ] Agree on the shared contract in section 15 of this plan.

**Done when:** every member can say what they deliver by Friday.

### 0.2 Ask the organizers (Member 1, Monday)

These answers can change our work, so send them today.

- [ ] Date, time and place of the TSYP14 final and of our pitch.
- [ ] Is the demo **inside** the 7 minutes, or separate?
- [ ] How is Phase 2 submitted: GitHub link, zip, video, slides?
- [ ] For the hidden test: does the jury give a **file**, or only coordinates and dates?
- [ ] Is **clean history** given before the attacked interval?
- [ ] Do we have **internet** during the hidden test?
- [ ] Which variables are attacked? Is "12 %" of the value, the range, or the standard deviation?
- [ ] How are detection and false alarms counted: per day or per attack?
- [ ] How is Sentinel-2 expected to be used?

**Done when:** the message is sent. If there is no answer by Thursday 26, send one reminder, then keep our current safe assumption: we support all three meanings of "12 %" and work with or without history.

### 0.3 Ask the university for VMs (Member 3, Monday)

- [ ] Send the VM request, including the warning about simulated attacks.
- [ ] Ask whether a phone **outside the campus** can reach the VM.

**Decision on Mon 30 Nov:**

| Answer | Use the university VMs for | Demo day runs on |
|---|---|---|
| Public IP with ports 80 and 443 | Everything | University, with Vultr ready as backup |
| Campus or VPN only | Team testing | Vultr |
| No answer | Nothing | Vultr |

### 0.4 Install tools (each member, by Tuesday)

- [ ] Docker Desktop with WSL 2.
- [ ] `docker run hello-world` works.
- [ ] Git access to the repository.
- [ ] Python environment works: `.venv\Scripts\python -m pytest` passes.

**Done when:** all four PCs pass these checks. A PC that cannot run Docker gets a university or cloud VM.

### 0.5 Clean the repository (Member 1, Tuesday)

- [ ] Merge the final Phase 1 branch into `main` and tag it `phase1-final`.
- [ ] Create the branch `phase2/live`.
- [ ] Decide which untracked files belong in Git. Keep large raw files and private files out.
- [ ] Add key files and folders to `.gitignore`. Today it only covers `.env` and `*.pem`.
- [ ] Do not touch the frozen export `D:\tsyp-submission`.

**Done when:** a teammate clones the repository and the tests pass.

### 0.6 Save a baseline (Member 4, Tuesday)

- [ ] Run all tests (164 expected).
- [ ] Run the standard scenario and save its summary as `results/baseline-phase1/`.
- [ ] Fix the figure bug in `scripts/make_readme_figures.py` (pass `magnitude=0.15` for drift).

**Done when:** we have one folder of numbers to compare every later change against.

### 0.7 Lock the test data (Member 4 chooses, Member 1 downloads, Tuesday)

- [ ] Check whether **2025 data** is available for the five stations. Year 2024 has already been looked at, so 2025 is our clean final test year.
- [ ] Pick **two held-out sites** outside our group, in different climates (for example one AZMET and one FAWN station not used in Phase 1).
- [ ] Download them with checksums, and do **not open or plot them**.
- [ ] Check the Kansas Mesonet data policy and write down how to cite it.

**Done when:** the held-out data is stored and the rule "nobody tunes on it" is agreed.

---

## 5. Stage 1: Green and gray (Tue 24 – Fri 27 Nov)

This is our first visible result. It proves the network, containers and live page work together.

### 1.1 Keys and enrolment (Member 3)

- [ ] Script that creates one key per station and a certificate signed by the root key.
- [ ] Certificates cover 2024 data and the event date.
- [ ] Each private key goes only to its own sensor volume. The base station gets public certificates only.

### 1.2 Sensor program, first version (Member 3)

- [ ] Starts, loads its key and its saved state.
- [ ] Sends a signed heartbeat every second (record type `HEARTBEAT`).
- [ ] Catches Docker's stop signal and sends a signed goodbye.
- [ ] Saves its next sequence number and last hash **before** sending, so a crash can never reuse a number.

### 1.3 Base station, first version (Member 3)

- [ ] `POST /ingest` receives binary records and verifies them.
- [ ] **Two verifiers:** one for readings and one for heartbeats, so they keep separate chains.
- [ ] Presence: online on a valid heartbeat, offline on a valid goodbye or after 3 seconds of silence.
- [ ] `GET /events` pushes every change live.

### 1.4 Docker Compose (Member 1)

- [ ] One image for the sensors, one for the base station.
- [ ] Sensors use a Compose **profile**, so they stay off until we start them by name.
- [ ] One volume per sensor.
- [ ] The program runs as the container's main process, so it receives the stop signal.

```powershell
docker compose up -d                  # base station only
docker compose up -d sensor-clay      # Clay turns green
docker compose stop sensor-clay       # Clay turns gray
docker compose --profile sensors up -d  # all five
```

### 1.5 Dashboard skeleton (Member 2)

- [ ] Five stations on a simple map or list.
- [ ] Green and gray update live, with no page reload.
- [ ] Readable on a phone.
- [ ] Reconnects by itself after a lost connection.

### Gate 1 (Friday 27 Nov)

- [ ] Each of the five containers turns green within about 1 second of running.
- [ ] `stop` turns it gray at once.
- [ ] `docker kill` turns it gray within about 3 seconds.
- [ ] A restart works, with no "replay" rejection.
- [ ] A forged heartbeat does not turn a station green.
- [ ] Another team member can reproduce it from the README notes.

**If it fails:** everyone helps Member 3 on Saturday. Nothing else matters until this works.

---

## 6. Stage 2: Real signed readings (Sat 28 – Mon 30 Nov)

### 2.1 Shared clock (Member 3)

- [ ] The base station owns the simulated day. Default speed: 1 day per second.
- [ ] Sensors ask the clock and send that day's reading.
- [ ] Readings are verified against **simulated time**, or they would all look late.

### 2.2 Sensor readings (Member 3)

- [ ] Reads the day's row, packs it (139 bytes), signs it and sends it.
- [ ] Each sensor sees **only its own** station file.
- [ ] A missing day is sent as "missing", never invented.

### 2.3 Durable base station (Member 3)

- [ ] SQLite stores readings, verdicts, trust, events and verifier state.
- [ ] The ledger is saved and re-checked every few seconds.
- [ ] A base station restart continues correctly.

### 2.4 Warm start (Members 3 and 4)

- [ ] Load clean history before the demo start day, so the detectors already have their windows.
- [ ] Choose the demo start day: it needs a real weather change early in the run.

---

## 7. Stage 3: The live brain (Tue 24 – Mon 30 Nov)

Member 4 starts now, in parallel with Stage 1.

### 3.1 One model pack per station

- [ ] For each of the five stations: calibration, detector S limits and detector M, fitted on 2021–2023.
- [ ] Saved in a versioned folder with checksums.
- [ ] One shared fusion model, unless the tests show a clear need for more.

### 3.2 Live scorer

- [ ] **Start with the simple way:** after each new day, re-run the existing scoring on that station's history up to today. This reuses tested code.
- [ ] Measure the time per station-day. Write a faster incremental version **only if** it is too slow for 1 day per second.

### 3.3 The most important test: no looking at the future

- [ ] **Prefix test:** the score for day *t* must be identical whether the data stops at day *t* or continues to the end of the year.
- [ ] If it fails, some feature uses future days. Fix it and **re-run the Phase 1 numbers**, because they could then be too optimistic.

### 3.4 Connect it (Members 3 and 4)

- [ ] Accepted reading → score → trust → band → dashboard color.
- [ ] Trust is stored on the base station, so a **restart does not clean a red station**.

### Gate 2 (Monday 30 Nov)

- [ ] A full year flows from 5 sensors to the dashboard on one PC.
- [ ] Live scores equal file-mode scores (automatic test).
- [ ] The prefix test passes.
- [ ] With no attack, the number of alarms matches the expected rate.
- [ ] Each day is scored fast enough to keep up with the clock.

---

## 8. Stage 4: Neighbours and rain (Mon 30 Nov – Thu 3 Dec)

### 4.1 Neighbour witness (Member 4)

- [ ] For each station: gap = station − median of trusted neighbours − usual monthly offset.
- [ ] Only **online and trusted** neighbours vote. Use **yesterday's trust** to choose them, so stations cannot judge each other in a circle.
- [ ] Fewer than 2 trusted neighbours: fall back on NASA POWER and the station's own model.

### 4.2 Keep the hidden test safe (Member 4)

- [ ] The jury's file may have **no neighbours**. File mode must keep working exactly as before in that case.
- [ ] Automatic test: without neighbours, results equal the baseline from step 0.6.

### 4.3 Rain check (Member 4)

- [ ] Rule: close neighbours got 5 mm or more, and this station reads dry.
- [ ] Use close stations only. Rock Springs and Clay read dry on 7–8 % of such days, so they are too far.
- [ ] Measure the false alarms of the exact final rule. Our 0-in-122 result used a slightly different rule.

### 4.4 Measure the gain (Member 4)

- [ ] Run the official attacks on the five stations, **with and without** neighbours.
- [ ] Compare detection, delay and false alarms.

**Decision at Gate 3:**

| Result | Decision |
|---|---|
| Detection up, false alarms not worse | Keep neighbours in the fusion |
| No clear gain | Keep them as a separate explainable alert, and do not change the fusion |
| False alarms worse | Change the limits once. If still worse, keep them out of the fusion |

---

## 9. Stage 5: The attacks (Tue 1 – Thu 3 Dec)

### 5.1 Link proxy (Member 3)

- [ ] Normal mode: forwards packets untouched.
- [ ] **Change:** +12 % on one value inside a signed packet → "forged".
- [ ] **Resend:** replays captured packets → "replay".
- [ ] **Block:** drops one sensor's records → gray while the container still runs, then a chain gap when released.

### 5.2 Hacked sensor (Member 3)

- [ ] Step 12 %, drift to 15 % over 30 days, replay 7 days.
- [ ] Applied **before signing**, using the same formulas as `attacks/official.py`.
- [ ] Automatic test: the live attack gives the same values as the official function.

### 5.3 Server intruder (Member 3)

- [ ] Rewrites one saved row in SQLite.
- [ ] The ledger check names the first broken record.

### 5.4 Attacker controller (Members 3 and 2)

- [ ] Private page: target, position, action, value, LAUNCH, Stop, Reset.
- [ ] Command ports stay on private networks.
- [ ] Reached only through an SSH tunnel, with a password.
- [ ] Each launch writes the truth to a **separate log** that the detector cannot read.

### 5.5 Reset (Member 3)

- [ ] Stops attacks and restores the base station **and** the sensor volumes to one matching clean snapshot.
- [ ] Sequence numbers stay consistent on both sides.
- [ ] Takes under 10 seconds.

### 5.6 Rehearsed presets (Members 3 and 4)

- [ ] Choose the exact attacks for stage: target, day, variable, size.
- [ ] Each preset must be caught in **at least 5 of 5** rehearsals at the chosen start day.
- [ ] Say clearly in the pitch that these are prepared scenarios. The hidden-test results are the honest overall score.

---

## 10. Stage 6: Dashboards (Sat 28 Nov – Thu 3 Dec)

### 6.1 Public dashboard (Member 2)

- [ ] Map with live colors and red links.
- [ ] Station page: chart against neighbours and NASA POWER.
- [ ] Trust curve.
- [ ] Event feed in plain words.
- [ ] Counters: accepted, rejected, ledger state.
- [ ] Farm decision with and without SensorGuard.
- [ ] Fake events first, so this work does not wait for the backend.

### 6.2 Stage view (Member 2)

- [ ] Attacker on the left, defender on the right, readable from the back of a room.
- [ ] One forged packet shows as **one incident**, not as "forged" plus "gap".
- [ ] Gray station with a red outline if it was quarantined before going offline.

### Gate 3 (Thursday 3 Dec)

- [ ] The full 2-minute demo runs on one PC, three times in a row.
- [ ] P1, P2 and P3 all work, and only the target changes color.
- [ ] Reset works between runs.
- [ ] Neighbour gain is measured, and the decision in step 4.4 is taken.

**If it fails:** apply the cut list in section 16 the same evening.

---

## 11. Stage 7: Win the hidden test (Wed 25 Nov – Sun 6 Dec)

### 7.1 Sentinel-2 (Member 1, starts Wed 25 Nov)

- [ ] Confirm Copernicus access with `scripts/check_cdse.py`.
- [ ] For each station and clear date: cloud share and vegetation (NDVI) around the station. Cache the results.
- [ ] First use: "the station claims full sun, the satellite sees clouds."
- [ ] **Keep it small.** If it is not working by Wed 2 Dec, keep the cached indicators as evidence on the dashboard and leave them out of the fusion.

### 7.2 Cold start (Member 2)

- [ ] A station with no clean history learns "normal" from NASA POWER's long-term climate.
- [ ] Test on Konza Prairie, which starts in October 2023.
- [ ] Report honestly how much weaker it is than a station with history.

### 7.3 Blind rehearsal 1 (Tue 1 Dec)

- [ ] Member 1 secretly injects attacks into **held-out site A**.
- [ ] Member 4 runs file mode without knowing the site's attack days.
- [ ] Score it, write the result, and fix the general problems it shows. Site A is now used.

### 7.4 Fewer false alarms (Member 4, Wed 2 – Fri 4 Dec)

- [ ] Set alarm limits on more clean data: the five-station group gives 15 station-years for 2021–2023.
- [ ] Report false alarms per station-year, old limits against new.

### 7.5 Evasion (Member 3, Fri 4 – Sun 6 Dec)

- [ ] Run the evasions left untested in Phase 1 (E3, E4, E8).
- [ ] Add "attack two neighbours at once".
- [ ] Report how far an attacker gets, including what we miss.

### 7.6 Blind rehearsal 2 (Sun 6 Dec)

- [ ] Same method on **held-out site B**, with the near-final code.
- [ ] After this, only bug fixes.

---

## 12. Stage 8: Deploy (Thu 3 – Sat 5 Dec)

### 8.1 Servers (Member 3)

- [ ] VM 1: sensors, proxy, attacker. VM 2: base station, dashboard, Caddy.
- [ ] Private network between them.
- [ ] Firewall: only 80 and 443 are public. SSH by key only, from our addresses.
- [ ] One script installs everything, so a server can be rebuilt quickly.
- [ ] New keys and passwords for the final.

### 8.2 Public access (Members 3 and 2)

- [ ] HTTPS address and QR code.
- [ ] Tested on Android and iPhone, on **mobile data, away from campus**.
- [ ] 20 phones or browser tabs open at once with no slowdown.

### 8.3 Backups (Member 3)

- [ ] Backup 1: everything on one laptop with our own router.
- [ ] Backup 2: the recorded video.
- [ ] Snapshots of the servers.

### Gate 4 (Saturday 5 Dec)

- [ ] Full demo runs on the final servers.
- [ ] Checked on at least 3 different phones outside the campus.
- [ ] The laptop backup works with the internet off.
- [ ] Attack ports are confirmed closed from outside, with a scan from another network.

---

## 13. Stage 9: Freeze and final numbers (Mon 7 – Tue 8 Dec)

### Gate 5: Feature freeze (Monday 7 Dec)

From now on, a change is allowed only if it fixes a bug in the demo or the results.

### 9.1 Final evaluation (Member 4)

- [ ] Freeze the configuration and record the commit.
- [ ] Run the final test on **2025** and the held-out sites, once.
- [ ] Report every metric the challenge asks for:

| Metric | Number to report |
|---|---|
| Detection quality | By attack, with and without neighbours |
| False alarms | Per station-year |
| Latency | Days to detect (attack), milliseconds per reading (system) |
| Memory | Peak memory of the base station |
| Security overhead | Bytes and milliseconds per record |
| Cold start | With and without history |
| Evasion | What is caught and what is missed |

### 9.2 Documentation (Member 1, with everyone)

- [ ] README: what it is, one-command run, demo guide, results, limits.
- [ ] Updated architecture and threat model.
- [ ] Data sources and citations, including Kansas Mesonet and Sentinel-2.
- [ ] Team names and logos (Phase 2 is not anonymous).
- [ ] Every number in the README matches a results file.

---

## 14. Stage 10: Pitch, submit, final day

### 10.1 Pitch (everyone, Fri 4 – Wed 9 Dec)

Extend the 5-minute deck to 7 minutes. Add the final numbers only after Stage 9.

| Time | Content |
|---|---|
| 0:00–1:00 | The problem: real tampering cases, and the water-sharing scenario |
| 1:00–2:00 | SensorGuard: stations, base station, four witnesses |
| 2:00–4:00 | **Live demo** |
| 4:00–5:30 | Results: hidden-site rehearsals, neighbours, false alarms, cost |
| 5:30–6:30 | New since Phase 1, and honest limits |
| 6:30–7:00 | What makes us different. Thank you |

- [ ] Slides final by Tue 8 Dec.
- [ ] Record the demo video on Sat 5 Dec, and again after the freeze if the demo changed.
- [ ] At least 3 full rehearsals with a timer, plus 5 runs of the demo alone.
- [ ] Question sheet with our answers:
  - Why trust your demo?
  - What if several stations are hacked?
  - What if the site has no neighbours?
  - What attack can you not catch?
  - Why not only use NASA POWER?
  - How does it scale to 1,000 stations?
  - What does it cost per reading?
  - What if the key is stolen?
  - Why containers and not real devices?

### Gate 6 (Wednesday 9 Dec)

- [ ] A member who did not build it clones the repository on a clean PC and runs it from the README alone.
- [ ] All tests pass.
- [ ] No secrets in the repository or its history.
- [ ] Pitch fits in 7:00, with the demo inside.
- [ ] Video backup is inside the slides and plays offline.

### Gate 7: Submit (Thursday 10 Dec)

- [ ] Merge to `main` and tag `phase2-final`.
- [ ] Prepare everything the organizers asked for in step 0.2.
- [ ] Submit, then open the submitted link from another account to check it.
- [ ] Keep Friday 11 December only for emergencies.

### Final day checklist

**The day before:** run the full demo on the servers, press Reset, charge everything, and put the slides and video on two USB drives.

**One hour before:**

- [ ] Base station running, all sensors stopped, clean state.
- [ ] QR code opens from a phone on mobile data.
- [ ] Terminal in big font, commands ready.
- [ ] SSH tunnel open and attacker page logged in.
- [ ] Hotspot, HDMI adapter and charger ready.

**If something breaks on stage:** say one sentence, switch to the backup, and keep going. Never debug in front of the jury.

**After the event:** delete the cloud servers and snapshots so billing stops, revoke the demo keys, and tell the university we are finished.

---

## 15. The shared contract

Agree on this at the first meeting, so all four members can work at the same time.

### Stations

| ID | Station | Container | Close neighbours for rain |
|---|---|---|---|
| 1 | Manhattan | `sensor-manhattan` | Rocky Ford, Ashland Bottoms |
| 2 | Rocky Ford | `sensor-rocky-ford` | Manhattan, Ashland Bottoms |
| 3 | Ashland Bottoms | `sensor-ashland` | Manhattan, Rocky Ford |
| 4 | Rock Springs | `sensor-rock-springs` | None close enough |
| 5 | Clay | `sensor-clay` | None close enough |
| 6 | Konza Prairie | Cold-start test only | |

### Reading payload

Status byte, then five values in this exact order: `temp_c`, `rh_pct`, `wind_ms`, `precip_mm`, `solar_mj_m2`.

### Base station routes

| Route | Who uses it | Purpose |
|---|---|---|
| `POST /ingest` | Proxy | Receives one binary record |
| `GET /clock` | Sensors | Returns the current simulated day |
| `GET /api/state` | Dashboard | Full current state, on page load |
| `GET /events` | Dashboard | Live updates |

### Attacker routes (private only)

| Route | Purpose |
|---|---|
| `POST /attack` | Launch one preset |
| `POST /stop` | Stop all attacks |
| `POST /reset` | Return to the clean snapshot |

### Live event format

```json
{"type": "station", "station": "clay", "day": "2024-06-14",
 "online": true, "trust": 0.97, "band": "trusted", "signature_ok": true}
```

Event types: `station`, `link`, `record`, `ledger`, `alert`.

| State | Color |
|---|---|
| Online, `trusted` | Green |
| Online, `de-weighted` | Orange |
| Online, `quarantined` | Red |
| Offline | Gray (red outline if it was quarantined) |

---

## 16. If we run late

### Cut in this order

1. Extreme-weather tuning (U11).
2. Extra dashboard polish and animations.
3. Sentinel-2 inside the fusion (keep the cached indicators).
4. The second hosting option (keep the laptop backup and the video).
5. P3 live on stage (keep it tested, and show it in the video).
6. Rain check inside the detector (keep it as a separate alert).
7. Neighbours inside the fusion (keep them as an explainable alert).

### Never cut

- Green and gray, P1 and P2 on stage
- File mode working on an unknown site
- At least one blind rehearsal
- False-alarm numbers
- One-command run and README
- Video backup
- A rehearsed pitch

### If fewer people are available

Do the work in this order:

1. Green and gray (Stage 1)
2. Live scorer (Stage 3)
3. Real readings (Stage 2)
4. P1 and P2 attacks (Stage 5)
5. Simple dashboard (Stage 6)
6. Hidden-test readiness (Stage 7: cold start, one blind rehearsal, false alarms)
7. Neighbours (Stage 4)
8. Docker packaging and README
9. Pitch and video

A working demo on one laptop beats a half-finished cloud setup.

---

## 17. Main risks

| Risk | What we do |
|---|---|
| Live scorer gives different results from file mode | Reuse the same code, and the automatic test at Gate 2 |
| A feature uses future days | Prefix test in step 3.3, re-run results if it fails |
| Neighbours do not improve detection | Decision table in step 4.4, and we report it honestly |
| The hidden file has no neighbours | File mode works alone, tested in step 4.2 |
| We tune on the test data by accident | 2025 and held-out sites are locked in step 0.7 |
| A stage attack is not detected | Rehearsed presets. If it still happens, say so and move to the next |
| Venue Wi-Fi fails | Servers keep running, laptop on hotspot, jury on mobile data |
| University VM unreachable on the day | Decide on 30 Nov, keep Vultr ready |
| Phones cannot open the dashboard | Plain page, tested on several phones, same view on the datashow |
| Keys or passwords leak | `.gitignore`, secret scan at Gate 6, new keys for the final |
| Attack ports exposed on the internet | Private networks, firewall, scan at Gate 4 |
| One member becomes unavailable | Daily check, shared contract, "fewer people" order |
| We run out of time | Gates, feature freeze on 7 Dec, cut list |

---

## 18. Calendar

| Date | Member 1 | Member 2 | Member 3 | Member 4 |
|---|---|---|---|---|
| **Mon 23** | Team meeting, organizer questions | Team meeting | Team meeting, university request | Team meeting |
| **Tue 24** | Clean repo, download held-out data | Install, dashboard skeleton | Keys and enrolment | Baseline, lock test data |
| **Wed 25** | Compose, start Sentinel-2 | Green and gray page | Sensor heartbeat | Model packs |
| **Thu 26** | Compose with profiles | Live updates, phone layout | Base station presence | Live scorer |
| **Fri 27** | Sentinel-2 | Connect to the real backend | Restart and forged tests | Prefix test |
| | **GATE 1** | | | |
| **Sat 28** | Sentinel-2 | Map and event feed | Shared clock | Connect scorer |
| **Sun 29** | Sentinel-2 cache | Station charts | Readings and SQLite | Live = file test |
| **Mon 30** | Sentinel-2 indicators | Trust curve, start cold start | Ledger, warm start | Start neighbours |
| | **GATE 2** | | **Decide hosting** | |
| **Tue 1** | Run blind rehearsal 1 | Cold start | Proxy attacks | Blind rehearsal 1, neighbours |
| **Wed 2** | Sentinel-2 go or no-go | Attacker page | Hacked sensor | Rain check, false alarms |
| **Thu 3** | Help integration | Stage view | Intruder, Reset, start deployment | Neighbour gain |
| | **GATE 3** | | | |
| **Fri 4** | Deployment docs | Phone tests | Servers, firewall | False alarms, presets |
| **Sat 5** | README draft | Dashboard fixes | HTTPS, backups, **record video** | Presets |
| | **GATE 4** | | | |
| **Sun 6** | Run blind rehearsal 2 | Slides | Evasion | Blind rehearsal 2 |
| **Mon 7** | **FEATURE FREEZE** | Bug fixes only | Bug fixes only | Final evaluation |
| | **GATE 5** | | | |
| **Tue 8** | README final | Slides final | Final video if needed | Result tables |
| **Wed 9** | Clean clone test | Full rehearsal | Full rehearsal on servers | Check every number |
| | **GATE 6** | | | |
| **Thu 10** | **SUBMIT** | Final rehearsal | Final server check | Final rehearsal |
| | **GATE 7** | | | |
| **Fri 11** | Emergency day only | | | |

---

## 19. Final score checklist

| Criterion | Points | We earn it when |
|---|---|---|
| End-to-end prototype | 20 | [ ] Sensors → link → base station → dashboard runs live from one command |
| Provenance and security | 15 | [ ] Signatures, sequence numbers, ledger and heartbeat catch P2 and P3 live |
| Processing and detection | 15 | [ ] One model per station, neighbours measured, Sentinel-2 indicators used |
| Hidden attack and evasion | 20 | [ ] Cold start, 2 blind rehearsals, evasion results written down |
| Metrics and accessibility | 10 | [ ] All required metrics reported, dashboard works on phones |
| Documentation | 10 | [ ] A clean clone runs from the README, sources cited |
| Pitch and questions | 10 | [ ] 7:00 rehearsed, demo inside, video backup, answers ready |

---

## 20. What we do first

Today, Monday 23 November:

1. Hold the team meeting and fill in the names.
2. Send the questions to the organizers.
3. Send the VM request to the university.
4. Everyone installs Docker and runs `docker run hello-world`.
