# Pitch talk and demo video

**Date:** 29 November 2026
**Status:** Done, after one independent review round. Not yet rehearsed aloud or tried on the real datashow.

## What was made

| Piece | File | What it is |
|---|---|---|
| Talk, 5 minutes or less | `D:\study 2eme\repovedamine\wordcue\films\sensorguard-p2-talk\build\SensorGuard-phase2-talk.html` | One offline HTML deck, 17 clicks, same drawing-office style as Phase 1. One large drawing of the whole architecture, explored part by part. Speaker notes in the presenter window (P). |
| How to present it | `...\sensorguard-p2-talk\PRESENTING.md` | Keys, timing, the order of the clicks, and the live demo steps that follow |
| Demo video for the submission | `D:\study 2eme\repovedamine\wordcue\films\sensorguard-p2-demo\build\SensorGuard-live-demo.mp4` | About 3 minutes, narrated with an AI voice (disclosed on screen). The real recording, paused after each attack, with zooms and frames on what happened. |

## How the video was made

1. `tools/capture.mjs` ran the real demo on the isolated Compose project (ports 8091 and 8093), at 1 simulated day
   per second: start the sensors (days paused), the on/off switch, then P2, P1 and P3, each followed by a pause, then
   Reset. It saved the screen stream of the stage screen and the dashboard, sharp 2x stills during each pause, and the
   position of every part of the screen.
2. The narration (Supertonic voice F2) drives the timing. The explanation parts zoom into the paused stills.
3. `tools/assemble.py` cuts the real recording in. It is never slowed down; when it is sped up, the tag says so
   (for example "LIVE RECORDING · 1.5x speed").

## Review

An independent reviewer checked every number against the work log and the results, and found four serious errors in the
first version. All were fixed:

- **The farm decision is not perfectly protected.** In the recording, "with SensorGuard" also said "Severe drought:
  payout" on 19 July, the day after the split. The narration now says: on 20 July the decisions differ, the day before
  both were wrong, and the correction is not perfect.
- The last card said "three layers" while two attacks were caught by layer 1. It now names the layer for each attack
  and adds the evaluation numbers.
- One frame suggested layer 2 values for a rejected packet. It now frames only the layer 1 checks.
- The talk's results chart put farm days (7.1 %) next to detection rates (94 %) on one scale. They are now separate.

## Re-recorded with the new dashboard (7 Dec 2026)

The first recording (29 Nov) showed the dashboard from before the 6.3 redesign. The demo was recorded again on the
current code (field map dashboard, plus the uncommitted pause fix in `clock.py`), and both pieces were rebuilt.

- `capture.mjs`: the dashboard scrolls under the new sticky top bar, so the Traffic and Detection sections are now
  scrolled to below it.
- The first clip (sensors starting) now shows the dashboard's **field map**: the stations turn green there.
- The narration follows what the new run shows: **three** of four detectors in alarm on Clay (was two); the decisions
  differ on **21 July** at the pause (they first split on 18 July, then "with SensorGuard" also said severe drought for
  two days, so "the correction is not perfect" stays); the rewritten Ashland record is from **24 July** (was 22 July);
  trust falls "within a few days". The frame on the P2 still now shows the traffic map (link under attack, signature
  failed), because the detection steps are above it on the new page. The "Decision" step is now called "Response".
- Reset took about 12 s in this run, so its clip plays at 2.4x (the tag says so).
- New video: 3:12, `films/sensorguard-p2-demo/build/SensorGuard-live-demo.mp4`, also copied to
  `films/sensorguard-p2-talk/SensorGuard-live-demo.mp4`. The talk deck's screens slide now shows the new dashboard.
- The old recording and builds are kept in `films/_backup-2026-11-29`.

## What remains

- Rehearse the talk aloud with the presenter timer: 601 words, about 4:20 at a calm pace.
- Try the deck and the stage screen on the real datashow.
- The demo shows **prepared scenarios on our clearest case** (Clay). Both pieces say so.
- If the demo data or the stations change, record again (`node tools/capture.mjs`), then rebuild both pieces.
