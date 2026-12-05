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

## What remains

- Rehearse the talk aloud with the presenter timer: 601 words, about 4:20 at a calm pace.
- Try the deck and the stage screen on the real datashow.
- The demo shows **prepared scenarios on our clearest case** (Clay). Both pieces say so.
- If the demo data or the stations change, record again (`node tools/capture.mjs`), then rebuild both pieces.
