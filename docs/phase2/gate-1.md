# Gate 1: Green and gray

**Date:** 23 November 2026 (planned for 27 November)
**Status:** Passed on this PC

## How to run it

```powershell
docker compose up -d --wait base
.venv\Scripts\python scripts/check_gate1.py
```

The script uses **real containers** and writes its result to `results/live/gate1.json`. Since Stage 4 it uses its own Compose project on port 8091, so your demo on port 8090 is not touched.

## Result: 15 of 15 checks passed

| Check | Result on a free CPU | Result at about 90 % CPU load |
|---|---|---|
| Container turns green after it starts | **0.11 to 0.13 s** | 0.19 to 0.42 s |
| `docker compose stop` turns gray (signed goodbye) | **0.27 to 0.33 s** | 0.44 to 0.61 s |
| `docker kill` turns gray (silence) | **2.64 to 3.24 s** | 3.00 to 3.54 s |
| Restart with no replay rejection | Pass, 0 rejections | Pass, 0 rejections |
| Forged heartbeat cannot turn a station green | Pass, HTTP 403 | Pass, HTTP 403 |
| Honest sensor still returns after a forgery | Pass | Pass |
| Base station holds only the public trust file | Pass | Pass |
| A sensor holds only its own key | Pass | Pass |
| A sensor has no base-station code | Pass | Pass |
| Containers do not run as root | Pass | Pass |
| A sensor's program files are read-only | Pass | Pass |
| No key inside either image | Pass | Pass |

All **178 project tests** pass: the 164 from Phase 1 plus 14 new ones.

## What is still open

- [ ] Commit and push this work, then repeat Gate 1 from a clean clone. The plan's "another member reproduces it" check is replaced by this, because one person now does the work.
- [ ] Test on a physical phone (Stage 8).

## Try it yourself

```powershell
# Open http://localhost:8090, then:
docker compose up -d sensor-clay
docker compose stop sensor-clay
docker compose --profile sensors up -d
docker compose kill sensor-ashland
```
