# Neighbours: results on 2024

Five stations, 252 attacks each. Mean of the stations.

## Overall

| variant      |   flagged |   quarantined |   no_defense |   defended |   wrong_and_trusted |
|:-------------|----------:|--------------:|-------------:|-----------:|--------------------:|
| current      |     0.688 |         0.493 |        0.063 |      0.047 |               0.513 |
| excuse_today |     0.683 |         0.462 |        0.063 |      0.047 |               0.518 |
| excuse_trust |     0.677 |         0.465 |        0.063 |      0.047 |               0.516 |

## False alarms on clean 2024, per station

| variant      |   orange_days |   red_days |   red_days_in_jan_feb |   quarantines |   decision_days_changed |
|:-------------|--------------:|-----------:|----------------------:|--------------:|------------------------:|
| current      |        12.200 |     16.600 |                16.600 |         0.600 |                   0.001 |
| excuse_today |        17.200 |      0.000 |                 0.000 |         0.000 |                   0.000 |
| excuse_trust |        18.600 |      0.000 |                 0.000 |         0.000 |                   0.000 |

## Per station, clean 2024

| station      | variant      |   orange_days |   red_days |   quarantines |   decision_days_changed |   red_days_in_jan_feb |   not_green_in_demo_window |
|:-------------|:-------------|--------------:|-----------:|--------------:|------------------------:|----------------------:|---------------------------:|
| manhattan    | current      |             9 |         22 |             1 |                   0.000 |                    22 |                          0 |
| manhattan    | excuse_trust |            23 |          0 |             0 |                   0.000 |                     0 |                          0 |
| manhattan    | excuse_today |            20 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rocky-ford   | current      |            24 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rocky-ford   | excuse_trust |             4 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rocky-ford   | excuse_today |             9 |          0 |             0 |                   0.000 |                     0 |                          0 |
| ashland      | current      |            15 |          0 |             0 |                   0.000 |                     0 |                          0 |
| ashland      | excuse_trust |             0 |          0 |             0 |                   0.000 |                     0 |                          0 |
| ashland      | excuse_today |             0 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rock-springs | current      |            10 |         35 |             1 |                   0.000 |                    35 |                          0 |
| rock-springs | excuse_trust |            42 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rock-springs | excuse_today |            37 |          0 |             0 |                   0.000 |                     0 |                          0 |
| clay         | current      |             3 |         26 |             1 |                   0.003 |                    26 |                          0 |
| clay         | excuse_trust |            24 |          0 |             0 |                   0.000 |                     0 |                          0 |
| clay         | excuse_today |            20 |          0 |             0 |                   0.000 |                     0 |                          0 |

## By attack

| attack   | relative_to   | variant      |   episodes |   flagged |   median_days_to_flag |   quarantined |   median_days_to_red |   wrong_days |   wrong_and_trusted |
|:---------|:--------------|:-------------|-----------:|----------:|----------------------:|--------------:|---------------------:|-------------:|--------------------:|
| drift    | range         | current      |        240 |     0.950 |                33.000 |         0.787 |               39.000 |        0.057 |               0.458 |
| drift    | range         | excuse_today |        240 |     0.950 |                33.000 |         0.787 |               39.000 |        0.056 |               0.467 |
| drift    | range         | excuse_trust |        240 |     0.950 |                33.000 |         0.787 |               39.000 |        0.056 |               0.458 |
| drift    | std           | current      |        240 |     0.383 |                45.500 |         0.142 |               62.500 |        0.025 |               0.675 |
| drift    | std           | excuse_today |        240 |     0.383 |                45.500 |         0.142 |               62.500 |        0.024 |               0.675 |
| drift    | std           | excuse_trust |        240 |     0.383 |                45.500 |         0.142 |               62.500 |        0.024 |               0.675 |
| drift    | value         | current      |        240 |     0.762 |                41.000 |         0.521 |               57.000 |        0.046 |               0.642 |
| drift    | value         | excuse_today |        240 |     0.762 |                41.000 |         0.521 |               57.000 |        0.045 |               0.642 |
| drift    | value         | excuse_trust |        240 |     0.762 |                41.000 |         0.521 |               57.000 |        0.045 |               0.642 |
| replay   | copy          | current      |         60 |     0.850 |                 1.000 |         0.783 |                1.000 |        0.186 |               0.167 |
| replay   | copy          | excuse_today |         60 |     0.750 |                 1.000 |         0.567 |                2.500 |        0.186 |               0.167 |
| replay   | copy          | excuse_trust |         60 |     0.750 |                 1.000 |         0.683 |                2.000 |        0.186 |               0.167 |
| step     | range         | current      |        160 |     0.931 |                 9.000 |         0.769 |                9.000 |        0.048 |               0.256 |
| step     | range         | excuse_today |        160 |     0.931 |                10.000 |         0.750 |                9.000 |        0.049 |               0.256 |
| step     | range         | excuse_trust |        160 |     0.931 |                11.000 |         0.738 |               16.000 |        0.050 |               0.256 |
| step     | std           | current      |        160 |     0.369 |                26.000 |         0.194 |               29.000 |        0.023 |               0.581 |
| step     | std           | excuse_today |        160 |     0.369 |                20.000 |         0.106 |               33.000 |        0.023 |               0.594 |
| step     | std           | excuse_trust |        160 |     0.331 |                23.000 |         0.106 |               33.000 |        0.023 |               0.594 |
| step     | value         | current      |        160 |     0.656 |                15.000 |         0.450 |               26.000 |        0.040 |               0.475 |
| step     | value         | excuse_today |        160 |     0.656 |                15.000 |         0.394 |               26.000 |        0.041 |               0.494 |
| step     | value         | excuse_trust |        160 |     0.644 |                17.000 |         0.388 |               26.500 |        0.041 |               0.487 |

## By variable (steps and drifts)

| variable    | variant      |   flagged |   quarantined |
|:------------|:-------------|----------:|--------------:|
| rh_pct      | current      |     0.590 |         0.287 |
| rh_pct      | excuse_today |     0.587 |         0.263 |
| rh_pct      | excuse_trust |     0.580 |         0.257 |
| solar_mj_m2 | current      |     0.747 |         0.613 |
| solar_mj_m2 | excuse_today |     0.750 |         0.603 |
| solar_mj_m2 | excuse_trust |     0.747 |         0.603 |
| temp_c      | current      |     0.883 |         0.730 |
| temp_c      | excuse_today |     0.877 |         0.700 |
| temp_c      | excuse_trust |     0.867 |         0.700 |
| wind_ms     | current      |     0.500 |         0.283 |
| wind_ms     | excuse_today |     0.507 |         0.260 |
| wind_ms     | excuse_trust |     0.500 |         0.257 |
