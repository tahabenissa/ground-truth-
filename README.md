# Trusted in-situ weather data

Entry for the TSYP14 technical challenge "Ground Truth Under Attack: Securing the Earth Observation Chain", Track 2 (False Data Injection, in-situ sensing).

Field weather stations are the ground truth behind irrigation advice, drought monitoring and index insurance. The system signs every station reading, checks each station against an independent witness (NASA POWER), gives each station a calibrated compromise probability and a trust score, and responds in four graded steps (de-weighting, verification request, quarantine, alert), so that a falsified reading does not silently drive a decision.

## Results in one paragraph

On three real stations (Arizona, Florida, Kansas), fitted on 2021–2023 and tested on 2024, with the attacker signing false values at the station: every seven-day replay is caught on its first day; 12 % steps and drifts to 15 % are caught in 83–95 % of cases when the percentage is read as relative to the value or the range; each detector raises about 4 false alarms per station-year. The defence cuts wrong-decision days by 31 % overall and up to 49 %. Attacks smaller than about 0.7 standard deviations of the normal station-to-reference difference (every "12 % of the standard deviation" case, most humidity and wind cases) are not stopped. Details: [docs/evaluation.md](docs/evaluation.md) and [docs/trust-and-response.md](docs/trust-and-response.md).

## Install

Python 3.12, from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
```

## Use it

```powershell
mingw32-make gui                                              # the control room (or: .\.venv\Scripts\python tools\sensorguard_gui.py)
mingw32-make assess FILE=station.csv LAT=32.48 LON=-109.93    # file mode on any station series (or: python scripts/assess.py)
```

**File mode** is what the hidden-site test looks like: a station series and its coordinates go in. NASA POWER for the same place and days is downloaded once and cached. The calibration and detectors are fitted on the first part of the series (assumed clean) and the rest is scored. Out come, per day, the compromise probability, the trust score and band, the actions with their reasons, the estimated onset of each episode, and the decision with and without the defence. Columns are recognised automatically (NASA POWER names included); sub-daily data is averaged per day.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m pytest                 # 155 tests, about 1 minute
.\.venv\Scripts\python.exe scripts\run_all.py        # standard scenario: 756 attacked runs, detectors S and M (about 10 min)
.\.venv\Scripts\python.exe scripts\run_trust.py      # probability, trust, responses, decisions with and without the defence (about 12 min)
```

Both scripts accept `--quick` to check the setup in a minute. Tables go to `results/eval/standard/summary.md` and `results/eval/trust/summary.md`.

The cleaned data the pipeline reads is committed in `data/clean_2021_2024/`. To rebuild it from the providers:

```powershell
.\.venv\Scripts\python.exe data\scripts\fetch_2021_2024.py                         # download into data/raw_2021_2024/
.\.venv\Scripts\python.exe data\scripts\clean.py data\raw_2021_2024 data\clean_2021_2024
```

## Layout

```
.
├── config/                 every setting, one YAML file per stage
│   ├── preparation.yaml      calibration against NASA POWER, residuals
│   ├── split.yaml            train 2021-2023, validation/test 2024
│   ├── detector_s.yaml       statistical detector
│   ├── config_m.yaml         learned detector
│   ├── evaluation.yaml       the standard-scenario grid
│   └── trust.yaml            fusion, trust bands, responses, decision product
├── src/sensorguard/        the package
│   ├── data/                 NASA POWER and station clients, cache with checksums
│   ├── attacks/              the three official attacks with exact labels
│   ├── trust/                layer 1: keys, signed records, verification, ledger
│   ├── processing/           calibration, residuals, detector S
│   ├── detect/               detector S runner, detector M, fusion, trust score
│   ├── response/             de-weighting, verification request, quarantine, alert
│   ├── product/              FAO-56 water balance and decision levels
│   ├── eval/                 scenario runners and metrics
│   ├── assess.py             file mode: any series + coordinates -> the whole defence
│   └── pipeline.py           one site end to end: data, attack, layer 1, preparation
├── scripts/                assess, run_all, run_trust, train_fusion, fetch_data, train_detector_m, analysis_tasks
├── tests/                  155 tests
├── tools/                  sensorguard_gui.py (the control room) and helper scripts
├── scenarios/              attack scenario files
├── data/
│   ├── raw_2021_2024/        provider files as downloaded
│   ├── clean_2021_2024/      one schema, full daily calendar (what the pipeline reads)
│   ├── raw/                  cache of the data clients (scripts/fetch_data.py)
│   └── scripts/              fetch_2021_2024.py, clean.py, verify.py
├── results/
│   ├── eval/                 standard scenario and trust results (summary.md in each)
│   ├── models*/              calibration, residuals, the saved detector M and fusion model
│   └── analysis*/, figures/  preparation checks and figures
├── docs/                   the documentation: start at docs/README.md
├── explanations/           plain-language explanation of the architecture
└── report/                 report sections and figures
```

Start reading at [docs/README.md](docs/README.md).
