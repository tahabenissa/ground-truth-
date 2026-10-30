"""CUSUM per-variable saturation: mean whitened residual in 2024 vs slack."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config, resolve_site_residuals
from sensorguard.processing.detector_s.cusum import CusumDetector
from sensorguard.processing.detector_s import stats

cfg = load_detector_config()
SITES = ["fawn", "azmet", "kansas"]
TRAIN_YEARS = [2021, 2022, 2023]
TEST_YEAR = 2024

print("=" * 60)
print("CUSUM PER-VARIABLE SATURATION ANALYSIS")
print("=" * 60)

for site in SITES:
    df = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
    tr_start = f"{min(TRAIN_YEARS)}-01-01"
    tr_end = f"{max(TRAIN_YEARS)}-12-31"
    te_start = f"{TEST_YEAR}-01-01"
    te_end = f"{TEST_YEAR}-12-31"
    tr = df.loc[tr_start:tr_end]
    te = df.loc[te_start:te_end]

    det = CusumDetector()
    p = det.fit(tr, cfg)

    print(f"\n{site}: threshold={p['threshold']:.4f}, slack={p['slack']:.4f}")
    print(f"  AR order: {p['order']}")
    for v in p["variables"]:
        col = cfg["residual_variables"][v]
        # Whitened residuals in 2024
        w = stats.whiten(te[col], np.asarray(p["coef"][v], dtype=float), p["sigma"][v], p["order"][v])
        w_vals = w.to_numpy(dtype=float)
        w_mean = np.mean(w_vals[np.isfinite(w_vals)])
        w_median = np.median(w_vals[np.isfinite(w_vals)])
        w_std = np.std(w_vals[np.isfinite(w_vals)])
        print(f"  {v}:")
        print(f"    whitened mean (2024) = {w_mean:.4f}")
        print(f"    whitened median (2024) = {w_median:.4f}")
        print(f"    whitened std (2024) = {w_std:.4f}")
        print(f"    slack k = {p['slack']:.4f}")
        # If |mean| > k, CUSUM will tend to accumulate (drift positive or negative)
        if abs(w_mean) > p['slack']:
            direction = "positive drift" if w_mean > 0 else "negative drift"
            print(f"    -> |mean|={abs(w_mean):.4f} > slack={p['slack']:.4f}: CUSUM will {direction}")
        else:
            print(f"    -> |mean|={abs(w_mean):.4f} <= slack={p['slack']:.4f}: CUSUM should reset on average")
        # Also show the CUSUM steady-state behavior
        # For iid N(0,1) with slack k, the CUSUM up accumulator has E[up] ≈ something
        # But the key point: if the true mean is non-zero, CUSUM will drift