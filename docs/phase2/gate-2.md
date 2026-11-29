# Gate 2: The live brain

**Date:** 23 November 2026 (planned for 30 November)
**Status:** Passed on this PC, 11 of 11

## How to run it

```powershell
.venv\Scripts\python scripts/check_gate2.py
```

It runs **all of 2024** on real containers at **2 days per second, twice the demo speed**, and writes `results/live/gate2.json`. Since Stage 4 it uses its own Compose project on port 8091, so your demo on port 8090 is not touched.

## Result

| Plan requirement | Result |
|---|---|
| A full year flows from 5 sensors | Pass, 1,830 station-days |
| Live scores equal file mode | Pass: probability, trust, bands and alarms |
| The prefix test passes | Pass, after fixing the replay matcher ([step 3.3](3.3-no-future-data.md)) |
| Alarms on clean data match the expected rate | Pass: 5.8 per station-year (Phase 1: about 4.7, on other stations) |
| Scoring keeps up with the clock | Pass: median 6 ms, longest queue 2 |
| Stations stay green during the demo window | Pass: 0 days not green, 15 June to 14 September |
| A restart keeps every trust and band | Pass |

Also passing after these changes: Gate 1 (15 of 15), the Stage 2 check (14 of 14) and all **224 project tests**.

## The main weakness this gate exposed

On clean data, stations still turn orange or red by themselves:

| Station | Clean days red | Clean days orange |
|---|---|---|
| Manhattan | 22 | 9 |
| Rocky Ford | 0 | 24 |
| Ashland Bottoms | 0 | 15 |
| Rock Springs | 35 | 10 |
| Clay | 26 | 3 |

Almost all of this follows **one real event: the January 2024 cold wave**. All five stations fell to about −20 °C together, and NASA POWER did not follow them closely enough.

- **The demo is safe:** it starts on 15 June and stays green until 14 September. Manhattan first turns orange on 15 September, so **a run must be reset before about 90 seconds of clean running**.
- **It costs points:** the false-alarm rate is our second tie-break.
- **The fix to test next:** the neighbour check in Stage 4. When all stations move together, it is real weather.

## What is still open

- [ ] Commit and push, then repeat the gates from a clean clone.
- [ ] Correct the old "replay on day 1" claim in the README, docs and talk deck.
- [ ] Fix or state the replay weakness found in [step 3.3](3.3-no-future-data.md).

## Try it yourself

```powershell
# Open http://localhost:8090, then:
docker compose --profile sensors up -d     # all five go green and show their trust
docker compose --profile sensors down -v   # delete the demo data
docker compose up -d base                  # clean restart
```
