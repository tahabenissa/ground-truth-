# Standard scenario results (file mode, development sites)

Sites: azmet, fawn, kansas. Episodes per detector: 756. Fit on the train years, scored on the validation year. Run time 10.2 min.

## False alarms on the clean validation year

| detector      |   false_alarms_per_station_year |   worst_site |   day_share |
|:--------------|--------------------------------:|-------------:|------------:|
| M             |                            3.99 |         3.99 |        0.01 |
| S             |                            4.32 |         4.99 |        0.01 |
| S or M        |                            7.65 |         8.98 |        0.02 |
| S:cusum       |                            2.66 |         3.99 |        0.01 |
| S:mahalanobis |                            2.00 |         2.99 |        0.01 |
| S:replay      |                            0.00 |         0.00 |        0.00 |
| S:trend       |                            4.32 |         6.99 |        0.10 |

Per site:

| detector      |   azmet |   fawn |   kansas |
|:--------------|--------:|-------:|---------:|
| M             |    3.99 |   3.99 |     3.99 |
| S             |    2.99 |   4.99 |     4.99 |
| S or M        |    5.99 |   8.98 |     7.98 |
| S:cusum       |    1.00 |   3.99 |     2.99 |
| S:mahalanobis |    2.00 |   1.00 |     2.99 |
| S:replay      |    0.00 |   0.00 |     0.00 |
| S:trend       |    0.00 |   6.99 |     5.99 |

## Detection per attack (S = detector S combined flag, M = detector M)

| detector   | attack   | relative_to   | rate (95% CI)           |   median_latency_days |   median_abs_onset_error_days |
|:-----------|:---------|:--------------|:------------------------|----------------------:|------------------------------:|
| M          | drift    | range         | 127/144 = 88% (82%-92%) |                 29.00 |                        nan    |
| M          | drift    | std           | 90/144 = 62% (54%-70%)  |                 36.00 |                        nan    |
| M          | drift    | value         | 121/144 = 84% (77%-89%) |                 31.00 |                        nan    |
| M          | replay   |               | 34/36 = 94% (82%-98%)   |                  0.00 |                        nan    |
| M          | step     | range         | 84/96 = 88% (79%-93%)   |                  6.50 |                        nan    |
| M          | step     | std           | 54/96 = 56% (46%-66%)   |                 11.00 |                        nan    |
| M          | step     | value         | 78/96 = 81% (72%-88%)   |                  9.50 |                        nan    |
| S          | drift    | range         | 123/144 = 85% (79%-90%) |                 32.00 |                         24.00 |
| S          | drift    | std           | 55/144 = 38% (31%-46%)  |                 48.00 |                         33.00 |
| S          | drift    | value         | 102/144 = 71% (63%-78%) |                 38.00 |                         27.00 |
| S          | replay   |               | 36/36 = 100% (90%-100%) |                  0.00 |                          1.00 |
| S          | step     | range         | 80/96 = 83% (75%-89%)   |                  6.50 |                          2.00 |
| S          | step     | std           | 34/96 = 35% (27%-45%)   |                 34.50 |                          6.00 |
| S          | step     | value         | 58/96 = 60% (50%-70%)   |                 11.50 |                          3.00 |
| S or M     | drift    | range         | 137/144 = 95% (90%-98%) |                 26.00 |                        nan    |
| S or M     | drift    | std           | 90/144 = 62% (54%-70%)  |                 31.00 |                        nan    |
| S or M     | drift    | value         | 128/144 = 89% (83%-93%) |                 27.00 |                        nan    |
| S or M     | replay   |               | 36/36 = 100% (90%-100%) |                  0.00 |                        nan    |
| S or M     | step     | range         | 90/96 = 94% (87%-97%)   |                  6.00 |                        nan    |
| S or M     | step     | std           | 57/96 = 59% (49%-69%)   |                 13.00 |                        nan    |
| S or M     | step     | value         | 80/96 = 83% (75%-89%)   |                 10.00 |                        nan    |

## Detector S detection rate per variable

| variable    |   ('drift', 'range') |   ('drift', 'std') |   ('drift', 'value') |   ('step', 'range') |   ('step', 'std') |   ('step', 'value') |
|:------------|---------------------:|-------------------:|---------------------:|--------------------:|------------------:|--------------------:|
| rh_pct      |                 0.44 |               0.06 |                 0.44 |                0.50 |              0.12 |                0.38 |
| solar_mj_m2 |                 1.00 |               0.64 |                 1.00 |                1.00 |              0.62 |                0.88 |
| temp_c      |                 1.00 |               0.61 |                 0.97 |                1.00 |              0.50 |                0.83 |
| wind_ms     |                 0.97 |               0.22 |                 0.42 |                0.83 |              0.17 |                0.33 |

## Detector S parts

| detector      | attack   | relative_to   |   detected |   episodes |   detection_rate |   median_latency_days |
|:--------------|:---------|:--------------|-----------:|-----------:|-----------------:|----------------------:|
| S:cusum       | drift    | range         |     123.00 |     144.00 |             0.85 |                 34.00 |
| S:cusum       | drift    | std           |      54.00 |     144.00 |             0.38 |                 47.00 |
| S:cusum       | drift    | value         |      95.00 |     144.00 |             0.66 |                 40.00 |
| S:cusum       | replay   |               |      30.00 |      36.00 |             0.83 |                  1.00 |
| S:cusum       | step     | range         |      77.00 |      96.00 |             0.80 |                  8.00 |
| S:cusum       | step     | std           |      26.00 |      96.00 |             0.27 |                 25.50 |
| S:cusum       | step     | value         |      56.00 |      96.00 |             0.58 |                 12.00 |
| S:mahalanobis | drift    | range         |     110.00 |     144.00 |             0.76 |                 40.00 |
| S:mahalanobis | drift    | std           |      19.00 |     144.00 |             0.13 |                 72.00 |
| S:mahalanobis | drift    | value         |      66.00 |     144.00 |             0.46 |                 47.50 |
| S:mahalanobis | replay   |               |      35.00 |      36.00 |             0.97 |                  0.00 |
| S:mahalanobis | step     | range         |      69.00 |      96.00 |             0.72 |                 10.00 |
| S:mahalanobis | step     | std           |      20.00 |      96.00 |             0.21 |                 44.50 |
| S:mahalanobis | step     | value         |      43.00 |      96.00 |             0.45 |                 24.00 |
| S:replay      | drift    | range         |       0.00 |     144.00 |             0.00 |                nan    |
| S:replay      | drift    | std           |       0.00 |     144.00 |             0.00 |                nan    |
| S:replay      | drift    | value         |       0.00 |     144.00 |             0.00 |                nan    |
| S:replay      | replay   |               |      36.00 |      36.00 |             1.00 |                  0.00 |
| S:replay      | step     | range         |       0.00 |      96.00 |             0.00 |                nan    |
| S:replay      | step     | std           |       0.00 |      96.00 |             0.00 |                nan    |
| S:replay      | step     | value         |       0.00 |      96.00 |             0.00 |                nan    |
| S:trend       | drift    | range         |      98.00 |     144.00 |             0.68 |                 44.50 |
| S:trend       | drift    | std           |      34.00 |     144.00 |             0.24 |                 55.00 |
| S:trend       | drift    | value         |      73.00 |     144.00 |             0.51 |                 50.00 |
| S:trend       | replay   |               |       5.00 |      36.00 |             0.14 |                  2.00 |
| S:trend       | step     | range         |      65.00 |      96.00 |             0.68 |                 33.00 |
| S:trend       | step     | std           |      18.00 |      96.00 |             0.19 |                 38.50 |
| S:trend       | step     | value         |      49.00 |      96.00 |             0.51 |                 37.00 |
