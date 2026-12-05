# Run the simulation from a clean clone (5 Dec 2026)

## What was asked
Push to GitHub everything someone else needs to run the live simulation without problems, and explain in the README how to start it.

## What was done
- **Found the missing piece:** `scripts/prepare_live_data.py` and `scripts/build_live_models.py` read `data/raw/neighbours/` (1.5 MB: 14 Kansas Mesonet stations and 6 NASA POWER files, 2021-24, with a checksum manifest). It was not in Git (doc 0.5 said "Wait: needs the Kansas Mesonet answer"), so a clone could not build the simulation. The user chose to **commit it** to the private repository. It was checked first: weather values only, no keys, tokens or personal data.
- Everything else a clone needs was already tracked (code, Dockerfiles, `compose.yaml`, `results/neighbours/neighbour_fusion.joblib`, `data/clean_2021_2024/`). Keys, the data split and the models are made on each computer by three commands and stay out of Git.
- **README:** a new section, "Quick start: run the live attack simulation", linked first in the contents. It covers the tools needed, then 4 steps (install, keys/data/models, Docker build and start, play an attack), the three pages and the attacker-page login, a table of the 7 attacks with what SensorGuard does (detection days from Stage 5), everyday commands, a troubleshooting table and the data sources (Kansas Mesonet, NASA POWER).
- The uncommitted Phase 2 work was committed with it: pause, sensor power switch, readings and heartbeats counted apart, the field-map dashboard, and work-log docs 6.2, 6.3 and the pitch/video notes.
- Branch `phase2/run-guide`, pushed to `origin`. Git Credential Manager was waiting on a login window, so the push used the `gh` login for that one command (`git -c credential.helper=... push`), and no Git setting was changed.

## Checks
- Full test suite before committing: **299 passed** (5 min 44 s).
- **Clean-clone rehearsal**, following the README word for word: clone of `phase2/run-guide` from GitHub into a scratch folder, fresh Python 3.12 venv, `pip install`, enrol, prepare (5 stations, 1,261 history days and 200 demo days each, 0 missing cells), build models (1 min 28 s), `docker compose --profile sensors build` (3 min 31 s), `up -d`, sensors up. Run as Compose project `sgfresh` on ports 8096/8097, so the user's demo was never touched.
  - After about 10 s: 5/5 sensors online, clock running (day 2024-06-23), 45 readings accepted, dashboard 200, attacker page 401 (asks for the login).
  - "Change a value on the link" (Rocky Ford): packets rejected, link marked attacked (forged).
  - "Hack the sensor: step +12 %" (Clay, onset 16 July): **quarantined** by 29 July, trust 0.02, probability 0.98.
  - Torn down with `docker compose -p sgfresh --profile sensors down -v`. The clone (with its throwaway keys) was deleted, and the user's `sensorguard` containers kept running.
- README fixed from the rehearsal: step 2 takes about 2 minutes (not 1), a hint added for `py -3.12`, and the login is a browser pop-up.

## Note
The clean-clone build retagged the shared image names `sensorguard/*:dev` with images built from this commit. The running demo keeps its old containers until the next `docker compose up -d`, which will then use the new dashboard.
