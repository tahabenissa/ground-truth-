"""Run the Random Forest upper-bound experiment and compare it with detector M.

Run train_detector_m.py first, then:
    python scripts/run_rf_reference.py
"""
from sensorguard.detect.supervised import run_rf_reference

if __name__ == "__main__":
    run_rf_reference()
