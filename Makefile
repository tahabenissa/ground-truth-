# Shortcuts for the attacks (Member 3).
# On this PC GNU Make is called mingw32-make:   mingw32-make help
#
# Results always go to:  results/attacks/<data name>/<attack>/<setting>/
# Each run of an attack first deletes that attack's old folder, so old files never pile up.

PY       := .venv/Scripts/python.exe
DATA_DIR := data/raw
OUT      := results/attacks
ATTACKS  := step drift replay
DATASETS := $(basename $(notdir $(wildcard $(DATA_DIR)/*.csv)))

scenario_step   := scenarios/standard/step_12pct.yaml
scenario_drift  := scenarios/standard/drift_15pct.yaml
scenario_replay := scenarios/standard/replay_7d.yaml

.DEFAULT_GOAL := help
.PHONY: help list settings data test attack attack-data attacks-all clean plot check-data check-attack

help:
	@echo.
	@echo   mingw32-make list                                  show the data files and the attacks
	@echo   mingw32-make settings ATTACK=step                  show the setting names of an attack
	@echo   mingw32-make attack DATA=semiarid ATTACK=step      run one attack on one data file
	@echo   mingw32-make attack DATA=semiarid ATTACK=step ONLY=T2M,up,value    only some settings
	@echo   mingw32-make attack-data DATA=semiarid             run the 3 attacks on one data file
	@echo   mingw32-make attacks-all                           run the 3 attacks on every data file
	@echo   mingw32-make plot DATA=semiarid                    plot one example of each attack
	@echo   mingw32-make clean                                 delete all attack results
	@echo   mingw32-make clean DATA=semiarid                   delete the results of one data file
	@echo   mingw32-make clean DATA=semiarid ATTACK=step       delete one attack of one data file
	@echo   mingw32-make data                                  download the 3 test sites from NASA POWER
	@echo   mingw32-make test                                  run the attack tests
	@echo.

list:
	@echo data files in $(DATA_DIR): $(if $(DATASETS),$(DATASETS),none - run: mingw32-make data)
	@echo attacks: $(ATTACKS)

settings: check-attack
	@$(PY) -m sensorguard.attacks.official --scenario $(scenario_$(ATTACK)) --list $(if $(ONLY),--only $(ONLY))

data:
	$(PY) member3/fetch_power.py $(DATA_DIR)

test:
	$(PY) -m pytest tests/test_attacks.py -q

# --- running attacks ----------------------------------------------------------
# run__<data>__<attack> runs one attack on one data file.
run__%:
	$(PY) -m sensorguard.attacks.official --scenario $(scenario_$(word 2,$(subst __, ,$*))) --input $(DATA_DIR)/$(word 1,$(subst __, ,$*)).csv --out $(OUT)/$(word 1,$(subst __, ,$*))/$(word 2,$(subst __, ,$*)) --clean $(if $(ONLY),--only $(ONLY))

attack: check-data check-attack run__$(DATA)__$(ATTACK)

attack-data: check-data $(addprefix run__$(DATA)__,$(ATTACKS))

attacks-all: $(foreach d,$(DATASETS),$(addprefix run__$(d)__,$(ATTACKS)))

plot: check-data
	$(PY) member3/plot_attacks.py $(DATA) $(OUT)/$(DATA)/plot.png

# --- cleaning -------------------------------------------------------------------
# clean                       -> results/attacks
# clean DATA=x                -> results/attacks/x
# clean DATA=x ATTACK=step    -> results/attacks/x/step
clean:
	$(PY) -c "import shutil, sys; shutil.rmtree(sys.argv[1], ignore_errors=True); print('deleted', sys.argv[1])" $(OUT)$(if $(DATA),/$(DATA)$(if $(ATTACK),/$(ATTACK)))

# --- checks ---------------------------------------------------------------------
check-data:
	$(if $(DATA),,$(error give DATA=<name>, one of: $(DATASETS)))
	$(if $(wildcard $(DATA_DIR)/$(DATA).csv),,$(error no file $(DATA_DIR)/$(DATA).csv - available: $(DATASETS)))

check-attack:
	$(if $(filter $(ATTACK),$(ATTACKS)),,$(error give ATTACK=<name>, one of: $(ATTACKS)))
