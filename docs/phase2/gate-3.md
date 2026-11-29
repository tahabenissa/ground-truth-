# Gate 3: the full demo

**Status:** Passed, 9 of 9.

## What was run

`scripts/check_gate3.py` ran the full demo **three times in a row** on one PC, at real demo speed (1 simulated day per second). It used the isolated project on ports 8091 and 8093.

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python -u scripts/check_gate3.py
```

Each demo:

1. A man in the middle changes a packet from Rocky Ford.
2. A hacked sensor on Clay signs a false temperature, until the farm decision differs.
3. An intruder rewrites a saved reading of Ashland Bottoms.
4. Reset.

## Results

| Check | Result |
|---|---|
| Man in the middle caught, station stays green | 3 of 3 |
| Hacked sensor quarantined | 3 of 3 |
| Only the hacked station changed color | 3 of 3 |
| Server break-in named by the ledger | 3 of 3 |
| Farm decision differs with SensorGuard | 3 of 3, on 18 July each time |
| Demo fits in 120 s | 36.3, 36.3 and 36.4 s |
| Reset under 10 s | 7.4, 7.78 and 7.16 s |
| Reset returns to a clean state | 3 of 3 |

On 18 July, the farm is told **"Severe drought: payout" without SensorGuard** and **"Dry: irrigate" with it**.

The neighbour gain was measured in [step 4.4](4.4-measure-the-gain.md), and the decision was to keep neighbours out of the trust decision.

## Effect on the farm decision

Measured offline on the live models, against the clean run of the same station, from each launch day until 30 September.

| Attack | Wrong farm days without | With SensorGuard |
|---|---|---|
| Step on **Clay**, launched 2 to 10 July | 11 to 14 | **0 to 1** |
| Step on Manhattan, launched 2 to 10 July | 20 to 26 | 9 to 10 |
| Replay on Clay, launched 2 to 10 July | 12 to 21 | 2 to 20 before [7.7](7.7-replay-response.md), **0 to 4 after** |

**Clay's step is the stage example because it shows the gain clearly. It is not the average case.** Before the replay
fix of step 7.7, the defense barely helped on some replays. The Gate 3 run itself was made before that fix.

## What this does not prove

- The 36 seconds is a script with no speaking. The spoken demo must be timed in rehearsal.
- "Only the target changed color" was read at fixed points of each run, not on every frame.
- Reset takes 7 to 8 s here, close to the 10 s limit. Keep heavy apps closed.
- It has not been tried on the real datashow or on jury phones.
