# Stage 2 check: real signed readings

**Date:** 23 November 2026
**Status:** Passed on this PC, 14 of 14

## How to run it

```powershell
.venv\Scripts\python scripts/check_stage2.py
```

It runs at 5 simulated days per second and writes `results/live/stage2.json`. Since Stage 4 it uses its own Compose project on port 8091, so your demo on port 8090 is not touched.

## Result

| Check | Result |
|---|---|
| Warm start loads 1,261 days per station | Pass, 6,305 station-days |
| Clock waits while no sensor is online | Pass |
| Clock starts when sensors come online | Pass |
| A stopped sensor sends nothing, and nothing is invented | Pass |
| A base-station restart keeps the day, counters and ledger | Pass |
| The run reaches its last day | Pass |
| Every stored value equals the source file | **979 readings, 0 different** |
| Only the sensor we stopped has a hole | Pass: Clay misses 21 days, the others 0 |
| No honest record was rejected | Pass |
| Ledger is intact and holds every reading | Pass, 979 entries, checked in 19 ms |
| The base station cannot read a demo day in advance | Pass, latest history day is 14 June |
| A sensor sees only its own file, read-only | Pass |
| An intruder rewriting a stored value is found | Pass, found 0.4 s after the change (at most about 3 s) |
| The break is still reported after a restart | Pass |

The first run scored 13 of 14 and exposed the two bugs described in [step 2.2](2.2-sensor-readings.md). The limit was not changed. The code was fixed.

## Other checks

| Check | Result |
|---|---|
| Gate 1 again, after the changes | 15 of 15 |
| All project tests | **210 passed** (164 from Phase 1 + 46 new) |
| Dashboard in Edge at desktop and 390 px phone size | Pass: day, live readings, ledger status, "LEDGER BROKEN" banner, no JavaScript errors |

## What is still open

- **Gate 2 is not passed yet.** It also needs the live scorer from Stage 3.
- Gate 2 asks for a **full year**, while the demo period is 200 days. Stage 3 must decide how to test this, for example with a temporary run from 1 January 2024.
- Nothing is committed or pushed.
- The live data comes from the cached Kansas Mesonet files. We still need their answer before including it in anything we share.

## Try it yourself

```powershell
# Open http://localhost:8090, then:
docker compose --profile sensors up -d     # all five turn green and the days start moving
docker compose stop sensor-clay            # Clay turns gray and its data stops
docker compose up -d sensor-clay           # Clay comes back at the current day
docker compose --profile sensors down -v   # delete the demo data
docker compose up -d base                  # clean restart
```
