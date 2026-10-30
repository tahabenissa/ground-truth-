# Trust score, responses and decisions (leave one site out)

Runs: 756 attacked + 3 clean site-years. Run time 11.8 min.

## Compromise probability on the held-out site

| site   |   brier |   brier_no_skill |   roc_auc |
|:-------|--------:|-----------------:|----------:|
| azmet  |   0.133 |            0.162 |     0.737 |
| fawn   |   0.138 |            0.162 |     0.700 |
| kansas |   0.139 |            0.162 |     0.682 |
| all    |   0.137 |            0.162 |     0.700 |

Reliability (all held-out days):

|         |       days |   mean_probability |   attacked_share |
|:--------|-----------:|-------------------:|-----------------:|
| 0.0-0.1 |  44367.000 |              0.084 |            0.105 |
| 0.1-0.2 | 142804.000 |              0.143 |            0.143 |
| 0.2-0.3 |  54637.000 |              0.238 |            0.215 |
| 0.3-0.4 |  13083.000 |              0.338 |            0.321 |
| 0.4-0.5 |   5570.000 |              0.448 |            0.451 |
| 0.5-0.6 |   3689.000 |              0.547 |            0.555 |
| 0.6-0.7 |   2875.000 |              0.651 |            0.678 |
| 0.7-0.8 |   3406.000 |              0.743 |            0.636 |
| 0.8-0.9 |   2993.000 |              0.851 |            0.868 |
| 0.9-1.0 |   4370.000 |              0.959 |            0.931 |

## Cost on honest stations (clean 2024)

| site   |   deweight_below |   quarantine_below |   deweighted_day_share |   quarantined_days_per_year |   quarantines_per_year |   verification_requests_per_year |   decision_days_changed_by_defence |
|:-------|-----------------:|-------------------:|-----------------------:|----------------------------:|-----------------------:|---------------------------------:|-----------------------------------:|
| azmet  |            0.608 |              0.516 |                  0.003 |                      10.977 |                  0.998 |                            0.998 |                              0.000 |
| fawn   |            0.568 |              0.485 |                  0.005 |                       6.986 |                  0.998 |                            0.998 |                              0.017 |
| kansas |            0.571 |              0.420 |                  0.137 |                       0.000 |                  0.000 |                            4.990 |                              0.006 |

## Responses during the attack

| attack   | relative_to   |   episodes | de-weighted             |   median days to de-weight | quarantined             |   median days to quarantine |   mean weight during attack |
|:---------|:--------------|-----------:|:------------------------|---------------------------:|:------------------------|----------------------------:|----------------------------:|
| drift    | range         |        144 | 131/144 = 91% (85%-95%) |                      24.00 | 122/144 = 85% (78%-90%) |                       33.00 |                        0.52 |
| drift    | std           |        144 | 82/144 = 57% (49%-65%)  |                      36.00 | 53/144 = 37% (29%-45%)  |                       50.00 |                        0.86 |
| drift    | value         |        144 | 123/144 = 85% (79%-90%) |                      31.00 | 109/144 = 76% (68%-82%) |                       38.00 |                        0.63 |
| replay   |               |         36 | 34/36 = 94% (82%-98%)   |                       0.00 | 34/36 = 94% (82%-98%)   |                        1.00 |                        0.12 |
| step     | range         |         96 | 83/96 = 86% (78%-92%)   |                       6.00 | 73/96 = 76% (67%-83%)   |                        7.00 |                        0.39 |
| step     | std           |         96 | 40/96 = 42% (32%-52%)   |                      17.00 | 26/96 = 27% (19%-37%)   |                       25.00 |                        0.88 |
| step     | value         |         96 | 69/96 = 72% (62%-80%)   |                       9.00 | 58/96 = 60% (50%-70%)   |                       12.50 |                        0.63 |

## Decisions: without (C0) and with (C4) the defence

| attack   | relative_to   |   episodes | C0 wrong decision (no defence)   | C4 wrong decision (full system)   | C4 wrong AND issued as TRUSTED   |   C0 wrong days |   C4 wrong days |   C4 wrong TRUSTED days |
|:---------|:--------------|-----------:|:---------------------------------|:----------------------------------|:---------------------------------|----------------:|----------------:|------------------------:|
| drift    | range         |        144 | 129/144 = 90% (84%-94%)          | 118/144 = 82% (75%-87%)           | 58/144 = 40% (33%-48%)           |            0.11 |            0.06 |                    0.02 |
| drift    | std           |        144 | 99/144 = 69% (61%-76%)           | 103/144 = 72% (64%-78%)           | 63/144 = 44% (36%-52%)           |            0.02 |            0.03 |                    0.01 |
| drift    | value         |        144 | 127/144 = 88% (82%-92%)          | 118/144 = 82% (75%-87%)           | 65/144 = 45% (37%-53%)           |            0.07 |            0.05 |                    0.02 |
| replay   |               |         36 | 21/36 = 58% (42%-73%)            | 20/36 = 56% (40%-70%)             | 0/36 = 0% (0%-10%)               |            0.16 |            0.12 |                    0.00 |
| step     | range         |         96 | 82/96 = 85% (77%-91%)            | 77/96 = 80% (71%-87%)             | 23/96 = 24% (17%-33%)            |            0.10 |            0.06 |                    0.02 |
| step     | std           |         96 | 65/96 = 68% (58%-76%)            | 68/96 = 71% (61%-79%)             | 43/96 = 45% (35%-55%)            |            0.02 |            0.03 |                    0.02 |
| step     | value         |         96 | 76/96 = 79% (70%-86%)            | 69/96 = 72% (62%-80%)             | 34/96 = 35% (27%-45%)            |            0.06 |            0.05 |                    0.02 |

Of the attacks that changed the decision without defence:

| attack   | relative_to   |   attacks that changed the decision without defence | still wrong with the full system   | wrong AND issued as TRUSTED   |
|:---------|:--------------|----------------------------------------------------:|:-----------------------------------|:------------------------------|
| drift    | range         |                                                 129 | 118/129 = 91% (85%-95%)            | 58/129 = 45% (37%-54%)        |
| drift    | std           |                                                  99 | 98/99 = 99% (94%-100%)             | 63/99 = 64% (54%-72%)         |
| drift    | value         |                                                 127 | 115/127 = 91% (84%-95%)            | 65/127 = 51% (43%-60%)        |
| replay   |               |                                                  21 | 18/21 = 86% (65%-95%)              | 0/21 = 0% (0%-15%)            |
| step     | range         |                                                  82 | 74/82 = 90% (82%-95%)              | 23/82 = 28% (19%-39%)         |
| step     | std           |                                                  65 | 63/65 = 97% (89%-99%)              | 43/65 = 66% (54%-76%)         |
| step     | value         |                                                  76 | 66/76 = 87% (77%-93%)              | 34/76 = 45% (34%-56%)         |

## Per variable

| variable    | attack   |   episodes |   deweighted |   quarantined |   wrong_c0 |   wrong_c4 |   wrong_trusted_c4 |
|:------------|:---------|-----------:|-------------:|--------------:|-----------:|-----------:|-------------------:|
| rh_pct      | drift    |        108 |         0.68 |          0.45 |       0.83 |       0.82 |               0.57 |
| rh_pct      | step     |         72 |         0.53 |          0.33 |       0.78 |       0.79 |               0.54 |
| solar_mj_m2 | drift    |        108 |         0.84 |          0.80 |       0.89 |       0.81 |               0.35 |
| solar_mj_m2 | step     |         72 |         0.83 |          0.75 |       0.79 |       0.68 |               0.24 |
| temp_c      | drift    |        108 |         0.91 |          0.86 |       0.88 |       0.81 |               0.36 |
| temp_c      | step     |         72 |         0.74 |          0.71 |       0.83 |       0.79 |               0.26 |
| wind_ms     | drift    |        108 |         0.69 |          0.52 |       0.69 |       0.69 |               0.44 |
| wind_ms     | step     |         72 |         0.57 |          0.39 |       0.69 |       0.71 |               0.35 |

## Fusion coefficients (one model per held-out site)

| site   |   intercept |   cusum_ratio |   cusum_recent |   maha_log |   replay_log |   trend_ratio |   m_flag |   m_recent |
|:-------|------------:|--------------:|---------------:|-----------:|-------------:|--------------:|---------:|-----------:|
| azmet  |       -2.24 |          1.12 |           0.54 |       1.71 |         0.09 |         -0.25 |     1.54 |      -0.02 |
| fawn   |       -2.46 |          1.77 |           0.59 |       0.93 |        -0.07 |         -0.33 |     1.39 |      -0.03 |
| kansas |       -1.55 |          1.72 |           0.79 |       1.58 |         0.37 |         -0.81 |     1.47 |      -0.03 |

## Example actions: azmet step_temp_c_up_value_2024-04-15

| date                | action               |   trust | reason                                                                                      |
|:--------------------|:---------------------|--------:|:--------------------------------------------------------------------------------------------|
| 2024-04-09 00:00:00 | quarantine           |    0.45 | learned detector M alarm; solar_mj_m2 up, step since about 2024-03-09                       |
| 2024-04-09 00:00:00 | alert                |    0.45 | learned detector M alarm; solar_mj_m2 up, step since about 2024-03-09                       |
| 2024-04-21 00:00:00 | release              |    0.62 | agrees with its context again                                                               |
| 2024-05-25 00:00:00 | verification request |    0.61 | lasting offset against NASA POWER (CUSUM); temp_c up, step since about 2024-04-12           |
| 2024-06-08 00:00:00 | verification request |    0.54 | unusual combination of variables against NASA POWER; temp_c up, step since about 2024-05-08 |
