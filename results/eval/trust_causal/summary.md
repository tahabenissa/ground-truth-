# Trust score, responses and decisions (leave one site out)

Runs: 756 attacked + 3 clean site-years. Run time 38.5 min.

## Compromise probability on the held-out site

| site   |   brier |   brier_no_skill |   roc_auc |
|:-------|--------:|-----------------:|----------:|
| azmet  |   0.123 |            0.162 |     0.759 |
| fawn   |   0.132 |            0.162 |     0.722 |
| kansas |   0.139 |            0.162 |     0.722 |
| all    |   0.131 |            0.162 |     0.731 |

Reliability (all held-out days):

|         |       days |   mean_probability |   attacked_share |
|:--------|-----------:|-------------------:|-----------------:|
| 0.0-0.1 |  75104.000 |              0.071 |            0.103 |
| 0.1-0.2 | 122594.000 |              0.139 |            0.130 |
| 0.2-0.3 |  34161.000 |              0.249 |            0.257 |
| 0.3-0.4 |  18669.000 |              0.342 |            0.296 |
| 0.4-0.5 |   6754.000 |              0.442 |            0.490 |
| 0.5-0.6 |   4455.000 |              0.542 |            0.551 |
| 0.6-0.7 |   3054.000 |              0.642 |            0.676 |
| 0.7-0.8 |   3050.000 |              0.749 |            0.629 |
| 0.8-0.9 |   3211.000 |              0.848 |            0.717 |
| 0.9-1.0 |   6742.000 |              0.972 |            0.950 |

## Cost on honest stations (clean 2024)

| site   |   deweight_below |   quarantine_below |   deweighted_day_share |   quarantined_days_per_year |   quarantines_per_year |   verification_requests_per_year |   decision_days_changed_by_defence |
|:-------|-----------------:|-------------------:|-----------------------:|----------------------------:|-----------------------:|---------------------------------:|-----------------------------------:|
| azmet  |            0.582 |              0.298 |                  0.038 |                       0.000 |                  0.000 |                            0.998 |                              0.000 |
| fawn   |            0.555 |              0.398 |                  0.000 |                       0.000 |                  0.000 |                            0.000 |                              0.000 |
| kansas |            0.564 |              0.330 |                  0.090 |                      28.941 |                  0.998 |                            1.996 |                              0.006 |

## Responses during the attack

| attack   | relative_to   |   episodes | de-weighted             |   median days to de-weight | quarantined             |   median days to quarantine |   mean weight during attack |
|:---------|:--------------|-----------:|:------------------------|---------------------------:|:------------------------|----------------------------:|----------------------------:|
| drift    | range         |        144 | 126/144 = 88% (81%-92%) |                      36.00 | 108/144 = 75% (67%-81%) |                       40.00 |                        0.57 |
| drift    | std           |        144 | 47/144 = 33% (26%-41%)  |                      50.00 | 18/144 = 12% (8%-19%)   |                       45.50 |                        0.91 |
| drift    | value         |        144 | 105/144 = 73% (65%-80%) |                      40.00 | 80/144 = 56% (47%-63%)  |                       40.50 |                        0.68 |
| replay   |               |         36 | 28/36 = 78% (62%-88%)   |                       1.00 | 22/36 = 61% (45%-75%)   |                        2.00 |                        0.49 |
| step     | range         |         96 | 77/96 = 80% (71%-87%)   |                       8.00 | 65/96 = 68% (58%-76%)   |                       14.00 |                        0.46 |
| step     | std           |         96 | 22/96 = 23% (16%-32%)   |                      31.00 | 12/96 = 12% (7%-21%)    |                       31.00 |                        0.90 |
| step     | value         |         96 | 62/96 = 65% (55%-73%)   |                      15.00 | 48/96 = 50% (40%-60%)   |                       18.50 |                        0.62 |

## Decisions: without (C0) and with (C4) the defence

| attack   | relative_to   |   episodes | C0 wrong decision (no defence)   | C4 wrong decision (full system)   | C4 wrong AND issued as TRUSTED   |   C0 wrong days |   C4 wrong days |   C4 wrong TRUSTED days |
|:---------|:--------------|-----------:|:---------------------------------|:----------------------------------|:---------------------------------|----------------:|----------------:|------------------------:|
| drift    | range         |        144 | 129/144 = 90% (84%-94%)          | 117/144 = 81% (74%-87%)           | 58/144 = 40% (33%-48%)           |            0.11 |            0.06 |                    0.02 |
| drift    | std           |        144 | 99/144 = 69% (61%-76%)           | 101/144 = 70% (62%-77%)           | 72/144 = 50% (42%-58%)           |            0.02 |            0.03 |                    0.02 |
| drift    | value         |        144 | 127/144 = 88% (82%-92%)          | 116/144 = 81% (73%-86%)           | 62/144 = 43% (35%-51%)           |            0.07 |            0.05 |                    0.02 |
| replay   |               |         36 | 21/36 = 58% (42%-73%)            | 22/36 = 61% (45%-75%)             | 4/36 = 11% (4%-25%)              |            0.16 |            0.17 |                    0.02 |
| step     | range         |         96 | 82/96 = 85% (77%-91%)            | 71/96 = 74% (64%-82%)             | 23/96 = 24% (17%-33%)            |            0.10 |            0.05 |                    0.02 |
| step     | std           |         96 | 65/96 = 68% (58%-76%)            | 67/96 = 70% (60%-78%)             | 51/96 = 53% (43%-63%)            |            0.02 |            0.03 |                    0.02 |
| step     | value         |         96 | 76/96 = 79% (70%-86%)            | 69/96 = 72% (62%-80%)             | 30/96 = 31% (23%-41%)            |            0.06 |            0.05 |                    0.02 |

Of the attacks that changed the decision without defence:

| attack   | relative_to   |   attacks that changed the decision without defence | still wrong with the full system   | wrong AND issued as TRUSTED   |
|:---------|:--------------|----------------------------------------------------:|:-----------------------------------|:------------------------------|
| drift    | range         |                                                 129 | 117/129 = 91% (84%-95%)            | 58/129 = 45% (37%-54%)        |
| drift    | std           |                                                  99 | 97/99 = 98% (93%-99%)              | 72/99 = 73% (63%-81%)         |
| drift    | value         |                                                 127 | 114/127 = 90% (83%-94%)            | 62/127 = 49% (40%-57%)        |
| replay   |               |                                                  21 | 21/21 = 100% (85%-100%)            | 4/21 = 19% (8%-40%)           |
| step     | range         |                                                  82 | 70/82 = 85% (76%-91%)              | 23/82 = 28% (19%-39%)         |
| step     | std           |                                                  65 | 64/65 = 98% (92%-100%)             | 51/65 = 78% (67%-87%)         |
| step     | value         |                                                  76 | 67/76 = 88% (79%-94%)              | 30/76 = 39% (29%-51%)         |

## Per variable

| variable    | attack   |   episodes |   deweighted |   quarantined |   wrong_c0 |   wrong_c4 |   wrong_trusted_c4 |
|:------------|:---------|-----------:|-------------:|--------------:|-----------:|-----------:|-------------------:|
| rh_pct      | drift    |        108 |         0.58 |          0.39 |       0.83 |       0.79 |               0.52 |
| rh_pct      | step     |         72 |         0.50 |          0.35 |       0.78 |       0.79 |               0.42 |
| solar_mj_m2 | drift    |        108 |         0.73 |          0.61 |       0.89 |       0.80 |               0.41 |
| solar_mj_m2 | step     |         72 |         0.69 |          0.56 |       0.79 |       0.60 |               0.26 |
| temp_c      | drift    |        108 |         0.85 |          0.71 |       0.88 |       0.81 |               0.33 |
| temp_c      | step     |         72 |         0.72 |          0.64 |       0.83 |       0.76 |               0.31 |
| wind_ms     | drift    |        108 |         0.41 |          0.19 |       0.69 |       0.69 |               0.52 |
| wind_ms     | step     |         72 |         0.32 |          0.19 |       0.69 |       0.72 |               0.46 |

## Fusion coefficients (one model per held-out site)

| site   |   intercept |   cusum_ratio |   cusum_recent |   maha_log |   replay_log |   trend_ratio |   gap7 |   gap30 |   m_flag |   m_recent |
|:-------|------------:|--------------:|---------------:|-----------:|-------------:|--------------:|-------:|--------:|---------:|-----------:|
| azmet  |       -3.25 |          0.04 |           0.20 |       0.92 |         0.05 |         -0.53 |   1.33 |    1.44 |     0.60 |      -0.14 |
| fawn   |       -3.79 |          0.27 |          -0.04 |       0.57 |        -0.07 |         -0.41 |   1.03 |    2.09 |     0.31 |      -0.20 |
| kansas |       -2.88 |          0.68 |           0.44 |       0.78 |         0.21 |         -1.37 |   1.61 |    1.55 |     0.21 |      -0.15 |

## Example actions: azmet step_temp_c_up_value_2024-04-15

| date                | action               |   trust | reason                                                                    |
|:--------------------|:---------------------|--------:|:--------------------------------------------------------------------------|
| 2024-03-23 00:00:00 | verification request |    0.57 | week-long gap against NASA POWER                                          |
| 2024-05-08 00:00:00 | verification request |    0.57 | month-long gap against NASA POWER; temp_c up, step since about 2024-04-12 |
| 2024-05-25 00:00:00 | verification request |    0.51 | month-long gap against NASA POWER                                         |
| 2024-06-08 00:00:00 | verification request |    0.38 | month-long gap against NASA POWER; temp_c up, step since about 2024-05-08 |
| 2024-06-30 00:00:00 | verification request |    0.55 | week-long gap against NASA POWER                                          |
