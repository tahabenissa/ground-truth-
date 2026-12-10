# Phase 2 work log

One document per step of [`full plan for phase 2.md`](../full%20plan%20for%20phase%202.md). Each one records what was really done, the exact commands, the results, the files changed, and what is still open.

**Status words**

- **Done:** the step's "Done when" is true.
- **Partly done:** some of the work is finished, and the document says what remains.
- **Waiting:** the next action belongs to a person or an outside reply.
- **Cancelled:** no longer needed.

## Stage 0: Prepare

| Step | Document | Status | What remains |
|---|---|---|---|
| 0.1 | [Team meeting](0.1-team-meeting.md) | Cancelled | Phase 2 is now done by one person |
| 0.2 | [Ask the organizers](0.2-ask-organizers.md) | Waiting | Send the message |
| 0.3 | [Ask the university for VMs](0.3-university-vms.md) | Waiting | Send the message, decide on 30 Nov |
| 0.4 | [Install tools](0.4-install-tools.md) | Done | Nothing |
| 0.5 | [Clean the repository](0.5-clean-repository.md) | Partly done | Choose which files to commit, then push |
| 0.6 | [Save a baseline](0.6-save-baseline.md) | Done | Nothing |
| 0.7 | [Lock the test data](0.7-lock-test-data.md) | Partly done | Kansas 2025 data needs consent or a manual download |

## Stage 1: Green and gray

| Step | Document | Status | What remains |
|---|---|---|---|
| 1.1 | [Keys and enrolment](1.1-keys-and-enrolment.md) | Done | New keys for the final |
| 1.2 | [Sensor program](1.2-sensor-program.md) | Done | Real readings in Stage 2 |
| 1.3 | [Base station](1.3-base-station.md) | Done | Durable state in Stage 2 |
| 1.4 | [Docker Compose](1.4-docker-compose.md) | Done | Nothing |
| 1.5 | [Dashboard skeleton](1.5-dashboard.md) | Done | Physical phone test in Stage 8 |
| Gate 1 | [Green and gray](gate-1.md) | **Passed**, 15 of 15 | Repeat from a clean clone after the commit |

## Stage 2: Real signed readings

| Step | Document | Status | What remains |
|---|---|---|---|
| 2.1 | [Shared clock](2.1-shared-clock.md) | Done | Nothing |
| 2.2 | [Sensor readings](2.2-sensor-readings.md) | Done | Kansas Mesonet answer before sharing the data |
| 2.3 | [Durable base station](2.3-durable-base-station.md) | Done | Store trust in Stage 3, rate limit in Stage 8 |
| 2.4 | [Warm start](2.4-warm-start.md) | Done | Detectors use it in Stage 3 |
| Check | [Stage 2 check](stage-2-check.md) | **Passed**, 14 of 14 | Gate 2 also needs Stage 3 |

## Stage 3: The live brain

| Step | Document | Status | What remains |
|---|---|---|---|
| 3.1 | [Model packs](3.1-model-packs.md) | Done | Nothing |
| 3.2 | [Live scorer](3.2-live-scorer.md) | Done | Nothing |
| 3.3 | [No future data](3.3-no-future-data.md) | Done | **Correct the old replay claim everywhere** |
| 3.4 | [Connect the brain](3.4-connect-the-brain.md) | Done | Attack buttons in Stage 5 |
| Gate 2 | [The live brain](gate-2.md) | **Passed**, 11 of 11 | False alarms after the January cold wave |

## Stage 4: Neighbours and rain

| Step | Document | Status | What remains |
|---|---|---|---|
| 4.1 | [Neighbour witness](4.1-neighbour-witness.md) | Done, as a separate alert | Choose the stage target |
| 4.2 | [Keep the hidden test safe](4.2-hidden-test-safe.md) | Done | Nothing |
| 4.3 | [Rain check](4.3-rain-check.md) | Done | Nothing |
| 4.4 | [Measure the gain](4.4-measure-the-gain.md) | Done: **neighbours stay out of the trust decision** | Optional: your choice on the two-witness rule |
| Check | [Stage 4 check](stage-4-check.md) | **Passed**, 8 of 8 | Clean final test needs 2025 data |

## Stage 5: The attacks

| Step | Document | Status | What remains |
|---|---|---|---|
| 5.1 | [Link proxy](5.1-link-proxy.md) | Done | Nothing |
| 5.2 | [Hacked sensor](5.2-hacked-sensor.md) | Done | Improve the response to replays |
| 5.3 | [Server intruder](5.3-server-intruder.md) | Done | Nothing |
| 5.4 | [Attacker controller](5.4-attacker-controller.md) | Done for the local demo | SSH tunnel and strong password if moved to a VM |
| 5.5 | [Reset](5.5-reset.md) | Done, slowest 8.48 s | Rehearse on the final PC |
| 5.6 | [Rehearsed presets](5.6-rehearsed-presets.md) | Done, each 5 of 5 | Correct the old replay claim |
| Check | [Stage 5 check](stage-5-check.md) | **Passed**, 19 of 19 | Earlier checks also repeated and passed |

## Stage 6: Dashboards

| Step | Document | Status | What remains |
|---|---|---|---|
| 6.1 | [Live dashboard and sensor picker](6.1-live-dashboard-and-sensor-picker.md) | Done | Test on real phones |
| 6.2 | [Stage view](6.2-stage-view.md) | Done | Try on the real datashow |
| 6.3 | [Dashboard redesign](6.3-dashboard-redesign.md) | Done | Rebuild the base image for the running demo |
| 6.4 | ["Who caught it?" card](6.4-who-caught-it.md) | Done, 15 of 15 browser checks (with the neighbours section) | Try on the real datashow; add one pause line to the presenter guide |
| 6.5 | [Demo shortcuts](6.5-demo-shortcuts.md) | Done, 8 of 8 on real containers | Try on the real datashow |
| – | [Run from a clean clone](run-from-a-clean-clone.md) | Done | Have a teammate try it on their own computer |
| – | [Live demo presenter guide](live-demo-presenter-guide.md) | Done | Rehearse aloud with a timer; `docker compose up -d base` for the pause fix |
| – | [Live demo script](live-demo-script.md) | Done: every click and every line, with the "Who caught it?" card | Rehearse aloud with a timer |
| Gate 3 | [The full demo](gate-3.md) | **Passed**, 9 of 9 | Time the spoken demo |

## Stage 7: Win the hidden test

| Step | Document | Status | What remains |
|---|---|---|---|
| 7.1 | Sentinel-2 | Waiting | Your Copernicus credentials in `.env` |
| 7.2 | Cold start | Not started | |
| 7.3 | Blind rehearsal on site A | Not started | Site A can be used only once |
| 7.4 | [Fewer false alarms](7.4-fewer-false-alarms.md) | Measured: rule B passes | Not wired into the live base station |
| 7.5 | Evasion | Not started | |
| 7.6 | Blind rehearsal on site B | Not started | |
| 7.7 | [Replay response](7.7-replay-response.md) | Done | Confirm on site A |

## Current state of the repository

- Working branch: `phase2/live`, created from `main` at `c21c838`.
- Local tag: `phase1-final` on `c21c838`.
- **Phase 2 is committed on `phase2/live` and pushed (29 Nov). Pull request: #22.** The tag `phase1-final` is on GitHub.
- All 294 tests pass.
- Check scripts run in their own Compose project on port 8091, so they never touch the demo on port 8090.
