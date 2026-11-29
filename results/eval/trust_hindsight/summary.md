# Replay hindsight (Phase 2, step 7.7)

Same scenario grid and leave-one-site-out protocol as `results/eval/trust_causal/` (3 Phase 1 sites, 756 attacks).
Pass 1 was computed once and reused for both versions, so the only difference is `response.replay_hindsight`.

| version                            | attack   |   runs |   no defence: wrong days |   with SensorGuard: wrong days |   any wrong decision |   wrong and issued as TRUSTED |
|:-----------------------------------|:---------|-------:|-------------------------:|-------------------------------:|---------------------:|------------------------------:|
| Before (results/eval/trust_causal) | drift    |    432 |                    0.069 |                          0.046 |                0.773 |                         0.444 |
| Before (results/eval/trust_causal) | replay   |     36 |                    0.161 |                          0.169 |                0.611 |                         0.111 |
| Before (results/eval/trust_causal) | step     |    288 |                    0.063 |                          0.042 |                0.719 |                         0.361 |
| Before (results/eval/trust_causal) | all      |    756 |                    0.071 |                          0.051 |                0.745 |                         0.397 |
| Replay hindsight                   | drift    |    432 |                    0.069 |                          0.046 |                0.773 |                         0.444 |
| Replay hindsight                   | replay   |     36 |                    0.161 |                          0.119 |                0.583 |                         0.083 |
| Replay hindsight                   | step     |    288 |                    0.063 |                          0.042 |                0.719 |                         0.361 |
| Replay hindsight                   | all      |    756 |                    0.071 |                          0.048 |                0.743 |                         0.396 |

## Cost on honest stations (clean 2024)

| site   |   deweight_below |   quarantine_below |   deweighted_day_share |   quarantined_days_per_year |   quarantines_per_year |   verification_requests_per_year |   decision_days_changed_by_defence |
|:-------|-----------------:|-------------------:|-----------------------:|----------------------------:|-----------------------:|---------------------------------:|-----------------------------------:|
| azmet  |            0.582 |              0.298 |                  0.038 |                       0.000 |                  0.000 |                            0.998 |                              0.000 |
| fawn   |            0.555 |              0.398 |                  0.000 |                       0.000 |                  0.000 |                            0.000 |                              0.000 |
| kansas |            0.564 |              0.330 |                  0.090 |                      28.941 |                  0.998 |                            1.996 |                              0.006 |
