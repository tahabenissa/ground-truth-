# Live demo presenter guide (5 Dec 2026)

## What was asked
The user runs the live attack demo on stage: they introduce the two screens (attacker console and dashboard), launch the attacks, pause the days and explain on the dashboard. They asked for a full plan as a PDF with pictures: what to click, which attack and when, when to pause, what to say, and what to do next.

## What was made
- **`docs/live-demo-presenter-guide.pdf`** (15 pages, about 2.9 MB):
  - cover and a one-page **run sheet** (each step: what you click, what to wait for, what to say while paused, what comes next);
  - setup checklist;
  - introduction of the attacker console (10 numbered marks) and of the dashboard (11 marks);
  - Resume;
  - **Attack 1** P2 "Change a value on the link" on Rocky Ford;
  - **Attack 2** P1 "Hack the sensor: step +12 %" on Clay, with the curves and checks as optional proof;
  - **Attack 3** P3 "Break into the server" on Ashland Bottoms;
  - optional sensor switch-off;
  - close with Reset;
  - likely jury questions and a troubleshooting table.
  
  Every step has Do / Watch for / Say / Then blocks.
- **Real screenshots**: `docs/demo-guide/capture.mjs` played the whole demo once on an isolated Compose project (`sgshots`, ports 8096/8097, headless Edge with playwright-core from wordcue), clicking the real attacker console. It saved 19 screenshots and the position of every element the guide points at (`boxes.json`), so the magenta numbered marks sit on the real elements. Timings are in `events.json`. The project was removed afterwards with `down -v`, and the user's demo was not touched.
- Source: `docs/demo-guide/build.py` writes `guide.html` and prints the PDF with headless Edge. Rebuild with `python docs/demo-guide/build.py`.

## Measured in the capture run (1 day/s)
| Moment | Result |
|---|---|
| P2 launched → first rejected packets | 1.8 s, 4 rejected when paused about 3 s later |
| P1 launched (29 June) → Clay suspicious | 0.6 s (30 June, trust 0.56) |
| P1 → Clay quarantined | 2.5 s (2 July, trust 0.24, probability 89 %) |
| P3 launched → LEDGER BROKEN | 1.5 s, entry #109, Ashland, 7 July |
| Sensor switched off → gray | 0.3 s |
| Reset | 6.0 s (first run 6.4 s) |

## Bug found and fixed
In the first capture, the dashboard said "Waiting for sensors / paused, no sensor online" while the presenter had paused the days. `SimClock.update()` reported a change only when the day or `running` changed. A pause pressed while no sensor was online (or a sensor coming online while paused) was never published, so the dashboard kept a stale clock. Now `update()` also reports a change of `paused` (`clock.py`, `_told_paused`). New test `test_a_pause_with_no_sensor_online_is_still_reported`. 87 live tests pass. The base image was rebuilt with the fix, and the second capture shows "Paused by the presenter" correctly.

## Not done / to know
- The user's running demo still uses the old base container. Run `docker compose up -d base` to switch to the rebuilt image, which has the pause fix and the field-map dashboard.
- Not committed or pushed yet.
- The spoken script is not timed aloud. The section estimates (45 s, 60 s, ...) add up to about 6 to 7 minutes with the optional parts.
- Which detector fires on Clay can vary a little between runs. The guide tells the presenter to read the red lines as shown.
