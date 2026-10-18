# Trusted in-situ weather data

Entry for the TSYP14 technical challenge "Ground Truth Under Attack: Securing the Earth Observation Chain", Track 2 (False Data Injection, in-situ sensing).

The tool signs every weather-station reading, compares the station with NASA POWER and Sentinel-2, and gives each station a trust score, so that a falsified reading does not drive a decision.

**Status: skeleton only.** The folders and files are in place and every module is an empty stub. Nothing runs yet.

## Layout

```
.
├── pyproject.toml       makes the package installable with pip install -e .
├── requirements.txt     dependencies
├── config/              variable names, units, POWER parameters, physical limits
├── scenarios/           every experiment is a YAML file here
├── src/sensorguard/     the package, one folder per stage
├── scripts/             fetch_data, assess, run_all
├── tests/               one test file per module
├── data/cache/          cached reference data with hashes (committed)
├── data/raw/            downloaded station files (not committed)
├── keys/                generated station and root keys (not committed)
├── results/             generated tables and plots (not committed)
├── report/              report sections and figures
├── docs/                planning documents
└── explanations/        plain-language explanation of the architecture
```

The file-by-file layout and who owns what are in [docs/code-architecture.pdf](docs/code-architecture.pdf). Start reading at [docs/README.md](docs/README.md).

## NASA POWER reference acquisition

The F1 data workflow reads approved sites from `scenarios/sites.yaml`, uses the
existing NASA POWER client, and caches exact JSON responses with SHA-256
manifests in `data/raw/power/`. The committed configuration intentionally has
no sites until the team approves coordinates, date ranges, and roles.

After installing the package in the active environment, run:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_data.py
```

For a strictly no-network run that requires an already valid cache entry:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_data.py --offline
```

Run the focused acquisition tests without contacting NASA:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_data_power.py tests\test_data_sites.py
```
