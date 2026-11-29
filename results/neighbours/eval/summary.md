# Neighbours: results on 2024

Five stations, 252 attacks each. Mean of the stations.

## Overall

| variant           |   flagged |   quarantined |   no_defense |   defended |   wrong_and_trusted |
|:------------------|----------:|--------------:|-------------:|-----------:|--------------------:|
| current           |     0.688 |         0.493 |        0.063 |      0.047 |               0.513 |
| neighbours        |     0.693 |         0.544 |        0.063 |      0.047 |               0.344 |
| s_only            |     0.491 |         0.183 |        0.063 |      0.052 |               0.707 |
| two_witness       |     0.718 |         0.598 |        0.063 |      0.047 |               0.428 |
| two_witness_first |     0.760 |         0.598 |        0.063 |      0.047 |               0.301 |

## False alarms on clean 2024, per station

| variant           |   orange_days |   red_days |   red_days_in_jan_feb |   quarantines |   decision_days_changed |
|:------------------|--------------:|-----------:|----------------------:|--------------:|------------------------:|
| current           |        12.200 |     16.600 |                16.600 |         0.600 |                   0.001 |
| neighbours        |        12.800 |     19.400 |                 0.000 |         0.200 |                   0.001 |
| s_only            |         6.600 |      0.000 |                 0.000 |         0.000 |                   0.000 |
| two_witness       |        34.800 |      0.800 |                 0.000 |         0.400 |                   0.000 |
| two_witness_first |        52.000 |      0.800 |                 0.000 |         0.400 |                   0.000 |

## Per station, clean 2024

| station      | variant           |   orange_days |   red_days |   quarantines |   decision_days_changed |   red_days_in_jan_feb |   not_green_in_demo_window |
|:-------------|:------------------|--------------:|-----------:|--------------:|------------------------:|----------------------:|---------------------------:|
| manhattan    | current           |             9 |         22 |             1 |                   0.000 |                    22 |                          0 |
| manhattan    | s_only            |             5 |          0 |             0 |                   0.000 |                     0 |                          0 |
| manhattan    | neighbours        |             0 |          0 |             0 |                   0.000 |                     0 |                          0 |
| manhattan    | two_witness_first |            23 |          0 |             0 |                   0.000 |                     0 |                          0 |
| manhattan    | two_witness       |            23 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rocky-ford   | current           |            24 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rocky-ford   | s_only            |             0 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rocky-ford   | neighbours        |            22 |         97 |             1 |                   0.005 |                     0 |                         20 |
| rocky-ford   | two_witness_first |           100 |          4 |             2 |                   0.000 |                     0 |                         17 |
| rocky-ford   | two_witness       |            85 |          4 |             2 |                   0.000 |                     0 |                          2 |
| ashland      | current           |            15 |          0 |             0 |                   0.000 |                     0 |                          0 |
| ashland      | s_only            |            12 |          0 |             0 |                   0.000 |                     0 |                          0 |
| ashland      | neighbours        |            32 |          0 |             0 |                   0.000 |                     0 |                         19 |
| ashland      | two_witness_first |            59 |          0 |             0 |                   0.000 |                     0 |                         22 |
| ashland      | two_witness       |             0 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rock-springs | current           |            10 |         35 |             1 |                   0.000 |                    35 |                          0 |
| rock-springs | s_only            |             7 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rock-springs | neighbours        |            10 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rock-springs | two_witness_first |            54 |          0 |             0 |                   0.000 |                     0 |                          0 |
| rock-springs | two_witness       |            42 |          0 |             0 |                   0.000 |                     0 |                          0 |
| clay         | current           |             3 |         26 |             1 |                   0.003 |                    26 |                          0 |
| clay         | s_only            |             9 |          0 |             0 |                   0.000 |                     0 |                          0 |
| clay         | neighbours        |             0 |          0 |             0 |                   0.000 |                     0 |                          0 |
| clay         | two_witness_first |            24 |          0 |             0 |                   0.000 |                     0 |                          0 |
| clay         | two_witness       |            24 |          0 |             0 |                   0.000 |                     0 |                          0 |

## By attack

| attack   | relative_to   | variant           |   episodes |   flagged |   median_days_to_flag |   quarantined |   median_days_to_red |   wrong_days |   wrong_and_trusted |
|:---------|:--------------|:------------------|-----------:|----------:|----------------------:|--------------:|---------------------:|-------------:|--------------------:|
| drift    | range         | current           |        240 |     0.950 |                33.000 |         0.787 |               39.000 |        0.057 |               0.458 |
| drift    | range         | neighbours        |        240 |     0.858 |                23.000 |         0.750 |               26.000 |        0.054 |               0.338 |
| drift    | range         | s_only            |        240 |     0.804 |                39.000 |         0.475 |               47.500 |        0.067 |               0.688 |
| drift    | range         | two_witness       |        240 |     0.963 |                26.000 |         0.892 |               35.500 |        0.054 |               0.375 |
| drift    | range         | two_witness_first |        240 |     0.950 |                22.000 |         0.892 |               35.500 |        0.054 |               0.279 |
| drift    | std           | current           |        240 |     0.383 |                45.500 |         0.142 |               62.500 |        0.025 |               0.675 |
| drift    | std           | neighbours        |        240 |     0.463 |                35.000 |         0.267 |               48.500 |        0.025 |               0.500 |
| drift    | std           | s_only            |        240 |     0.175 |                57.500 |         0.004 |               56.000 |        0.025 |               0.817 |
| drift    | std           | two_witness       |        240 |     0.404 |                44.000 |         0.275 |               55.000 |        0.025 |               0.637 |
| drift    | std           | two_witness_first |        240 |     0.517 |                38.000 |         0.275 |               55.000 |        0.025 |               0.446 |
| drift    | value         | current           |        240 |     0.762 |                41.000 |         0.521 |               57.000 |        0.046 |               0.642 |
| drift    | value         | neighbours        |        240 |     0.750 |                31.500 |         0.667 |               42.500 |        0.043 |               0.442 |
| drift    | value         | s_only            |        240 |     0.508 |                46.000 |         0.092 |               63.000 |        0.050 |               0.817 |
| drift    | value         | two_witness       |        240 |     0.783 |                36.000 |         0.700 |               47.000 |        0.045 |               0.537 |
| drift    | value         | two_witness_first |        240 |     0.804 |                31.000 |         0.700 |               47.000 |        0.045 |               0.400 |
| replay   | copy          | current           |         60 |     0.850 |                 1.000 |         0.783 |                1.000 |        0.186 |               0.167 |
| replay   | copy          | neighbours        |         60 |     0.950 |                 0.000 |         0.833 |                1.000 |        0.191 |               0.067 |
| replay   | copy          | s_only            |         60 |     0.483 |                 1.000 |         0.317 |                4.000 |        0.186 |               0.550 |
| replay   | copy          | two_witness       |         60 |     0.800 |                 1.000 |         0.867 |                1.000 |        0.187 |               0.100 |
| replay   | copy          | two_witness_first |         60 |     0.750 |                 0.000 |         0.867 |                1.000 |        0.187 |               0.050 |
| step     | range         | current           |        160 |     0.931 |                 9.000 |         0.769 |                9.000 |        0.048 |               0.256 |
| step     | range         | neighbours        |        160 |     0.825 |                 3.000 |         0.681 |                4.000 |        0.049 |               0.181 |
| step     | range         | s_only            |        160 |     0.787 |                10.000 |         0.381 |               14.000 |        0.061 |               0.450 |
| step     | range         | two_witness       |        160 |     0.963 |                 8.000 |         0.850 |                9.500 |        0.049 |               0.194 |
| step     | range         | two_witness_first |        160 |     0.994 |                 7.000 |         0.850 |                9.500 |        0.049 |               0.106 |
| step     | std           | current           |        160 |     0.369 |                26.000 |         0.194 |               29.000 |        0.023 |               0.581 |
| step     | std           | neighbours        |        160 |     0.431 |                13.000 |         0.188 |               21.000 |        0.024 |               0.350 |
| step     | std           | s_only            |        160 |     0.206 |                14.000 |         0.019 |                5.000 |        0.022 |               0.706 |
| step     | std           | two_witness       |        160 |     0.431 |                23.000 |         0.188 |               24.000 |        0.024 |               0.481 |
| step     | std           | two_witness_first |        160 |     0.525 |                18.000 |         0.188 |               24.000 |        0.024 |               0.338 |
| step     | value         | current           |        160 |     0.656 |                15.000 |         0.450 |               26.000 |        0.040 |               0.475 |
| step     | value         | neighbours        |        160 |     0.738 |                 6.000 |         0.575 |               10.500 |        0.039 |               0.237 |
| step     | value         | s_only            |        160 |     0.463 |                18.000 |         0.062 |               20.000 |        0.044 |               0.725 |
| step     | value         | two_witness       |        160 |     0.738 |                14.000 |         0.544 |               19.000 |        0.040 |               0.331 |
| step     | value         | two_witness_first |        160 |     0.781 |                 9.000 |         0.544 |               19.000 |        0.040 |               0.219 |

## By variable (steps and drifts)

| variable    | variant           |   flagged |   quarantined |
|:------------|:------------------|----------:|--------------:|
| rh_pct      | current           |     0.590 |         0.287 |
| rh_pct      | neighbours        |     0.683 |         0.520 |
| rh_pct      | s_only            |     0.300 |         0.023 |
| rh_pct      | two_witness       |     0.670 |         0.513 |
| rh_pct      | two_witness_first |     0.720 |         0.513 |
| solar_mj_m2 | current           |     0.747 |         0.613 |
| solar_mj_m2 | neighbours        |     0.827 |         0.677 |
| solar_mj_m2 | s_only            |     0.640 |         0.217 |
| solar_mj_m2 | two_witness       |     0.780 |         0.690 |
| solar_mj_m2 | two_witness_first |     0.860 |         0.690 |
| temp_c      | current           |     0.883 |         0.730 |
| temp_c      | neighbours        |     0.920 |         0.857 |
| temp_c      | s_only            |     0.743 |         0.373 |
| temp_c      | two_witness       |     0.957 |         0.827 |
| temp_c      | two_witness_first |     0.967 |         0.827 |
| wind_ms     | current           |     0.500 |         0.283 |
| wind_ms     | neighbours        |     0.290 |         0.063 |
| wind_ms     | s_only            |     0.283 |         0.090 |
| wind_ms     | two_witness       |     0.450 |         0.307 |
| wind_ms     | two_witness_first |     0.497 |         0.307 |
