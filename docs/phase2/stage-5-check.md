# Stage 5 check

**Status:** Passed, 19 of 19.

## What was run

Everything ran on real containers in the isolated project `sensorguard-check` (ports 8091 and 8093), so the demo on port 8090 was not touched.

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python -u scripts/check_stage5.py
```

## Results

| Check | Result |
|---|---|
| All five sensors online through the link proxy | Pass |
| Detector cannot read the truth log | Pass |
| Sensors and proxy cannot write attack commands | Pass |
| Sensors cannot reach the base station directly | Pass |
| Intruder has no network | Pass |
| Attacker page is local only and needs its password | Pass |
| Reset needs the private token | Pass |
| Clean run: Clay and Manhattan stay green, neighbours agree | Pass |
| Each of the 7 presets caught 5 of 5 | Pass, 35 of 35 |
| Reset under 10 s | Pass, slowest 8.48 s over 36 resets |
| Every launch is in the truth log | Pass, 35 of 35 |

## Earlier checks, repeated on the new network

Sensors now send through the link proxy, so all earlier stage checks were run again.

| Check | Result |
|---|---|
| Gate 1: green and gray | **15 of 15** |
| Stage 2: signed readings | **14 of 14** |
| Gate 2: the live brain | **11 of 11** |
| Stage 4: neighbours and rain | **8 of 8** |

All **287 automatic tests** pass.

## What is still open

- The response to replays is weak in the full evaluation: 22 of 36 quarantined, and 16.9 % wrong decisions against 16.1 % with no defense.
- The old "replay caught on day 1" claim is still in the README, docs and talk deck.
- The slowest Reset (8.48 s) is close to the 10 s limit. Rehearse on the PC used for the final.
- These are prepared scenarios on chosen sensors and days. The hidden-test results are the honest overall score.
- Nothing from Phase 2 is committed or pushed yet.
