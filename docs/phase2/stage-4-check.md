# Stage 4 check: neighbours and rain

**Date:** 23 November 2026
**Status:** Passed on this PC, 8 of 8

## How to run it

```powershell
.venv\Scripts\python scripts/check_stage4.py
```

It uses a temporary copy of the data in which **Clay signs a false temperature** (+5.57 °C from 1 July) and **Manhattan's rain gauge is covered** (20 June to 20 August). It runs at 4 simulated days per second and writes `results/live/stage4.json`.

## Result

| Check | Result |
|---|---|
| The neighbour check follows the run | Pass |
| The neighbours call out the hacked sensor | Pass: "disagree on temperature", day 2 of the attack |
| No honest station is called out | Pass: 0 days at all four |
| The covered rain gauge is caught | Pass: first alarm 4 July, 14 days after it was covered |
| No other station raises a rain alarm | Pass |
| A quarantined liar loses its vote | Pass: its neighbours drop to 3 voters |
| With too few neighbours, it gives no verdict | Pass |
| A base-station restart keeps the verdicts | Pass |

## Other checks after these changes

| Check | Result |
|---|---|
| Gate 1 | 15 of 15 |
| Stage 2 check | 14 of 14 |
| Gate 2: live scores still equal file mode | 11 of 11 |
| All project tests | **252 passed** |

## Problems found and fixed

| Problem | Fix |
|---|---|
| **My check deleted the running demo.** It ran `down -v` on the project you were using. Only the simulated run was lost; keys, models and data were safe | All check scripts now run in their own Compose project, `sensorguard-check`, on **port 8091**. Your demo on port 8090 is never touched, and this was verified by comparing its container before and after |
| A reading that arrived slightly late could change a neighbour verdict after a restart | The exact neighbour state is now saved after each day |
| The neighbour check slowed the base station's start | It now recalculates only the last month before scoring |

## What is still open

- [ ] Commit and push.
- [ ] Choose the hacked-sensor target for the stage: Clay or Manhattan (Stage 5).
- [ ] Optional: decide whether to adopt the two-witness rule despite the failed criterion ([step 4.4](4.4-measure-the-gain.md)).
- [ ] Get Kansas 2025 data for a clean final test.

## Try it yourself

```powershell
docker compose up -d base                  # loads the newest version
# Open http://localhost:8090, then:
docker compose --profile sensors up -d     # each station shows "Neighbours agree (4 voting)"
docker compose stop sensor-clay            # the others now show 3 voting
docker compose --profile sensors down -v   # delete the demo data
docker compose up -d base                  # clean restart
```
