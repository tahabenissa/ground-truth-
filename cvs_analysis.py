"""CV threshold analysis: year-block cross-validation for detector S thresholds."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config, resolve_site_residuals
from sensorguard.processing.detector_s.cusum import CusumDetector

cfg = load_detector_config()
SITES = ["fawn", "azmet", "kansas"]
TRAIN_YEARS = [2021, 2022, 2023]  # ints
TEST_YEAR = 2024
TARGET = 0.01

df_sites = {}
for site in SITES:
    df_sites[site] = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)

print("=" * 60)
print("YEAR-BLOCK CROSS-VALIDATION THRESHOLDS")
print("=" * 60)

for site in SITES:
    df = df_sites[site]
    print(f"\n{site}: total days = {len(df)}")
    years_present = sorted(set(df.index.year))
    print(f"  Years present: {years_present}")

    cv_scores = {y: [] for y in TRAIN_YEARS}

    for y in TRAIN_YEARS:
        other_years = [yy for yy in TRAIN_YEARS if yy != y]
        train_df = df[df.index.year.isin(other_years)]
        test_df = df[df.index.year == y]

        print(f"  year {y}: train_days={len(train_df)}, test_days={len(test_df)}")

        if train_df.empty or test_df.empty:
            print(f"    SKIP: empty train or test")
            continue

        det = CusumDetector()
        p = det.fit(train_df, cfg)
        out = det.score(test_df, p, cfg)
        scored = out["score"].notna()

        n_scored = int(scored.sum())
        print(f"    scored_days={n_scored}/{len(test_df)}")

        if n_scored > 0:
            scores = out.loc[scored, "score"].tolist()
            cv_scores[y] = scores
            print(f"    score range: [{min(scores):.4f}, {max(scores):.4f}], n={len(scores)}")

    # Compute CV threshold from pooled scores
    all_scores = []
    for y in TRAIN_YEARS:
        if y in cv_scores and cv_scores[y]:
            all_scores.extend(cv_scores[y])

    if all_scores:
        cv_threshold = float(np.quantile(all_scores, 1 - TARGET))
        print(f"  Pooled CV scores: {len(all_scores)}")
        print(f"  CV threshold at 1-{TARGET:.2f} = {cv_threshold:.4f}")
        print(f"  Score range: [{min(all_scores):.4f}, {max(all_scores):.4f}]")

    # Now compute FAR on 2024 with this CV threshold
    tr_start = f"{TRAIN_YEARS[0]}-01-01"
    tr_end = f"{TRAIN_YEARS[-1]}-12-31"
    te_start = f"{TEST_YEAR}-01-01"
    te_end = f"{TEST_YEAR}-12-31"
    tr = df.loc[tr_start:tr_end]
    te = df.loc[te_start:te_end]

    # Fit on full train 2021-2023
    det_full = CusumDetector()
    p_full = det_full.fit(tr, cfg)
    out_full = det_full.score(te, p_full, cfg)
    scored_full = out_full["score"].notna()

    # FAR with original threshold
    mask_orig = scored_full & (out_full["score"] > p_full["threshold"])
    far_orig = int(mask_orig.sum()) / int(scored_full.sum()) if scored_full.any() else 0
    n_orig_flags = int(mask_orig.sum())

    # FAR with CV threshold
    mask_cv = scored_full & (out_full["score"] > cv_threshold) if all_scores else mask_orig
    far_cv = int(mask_cv.sum()) / int(scored_full.sum()) if scored_full.any() else 0
    n_cv_flags = int(mask_cv.sum())

    print(f"  2024 FAR with original threshold (h=4.0): {far_orig:.4f} ({n_orig_flags} flags)")
    print(f"  2024 FAR with CV threshold ({TARGET} target): {far_cv:.4f} ({n_cv_flags} flags)")

print("\n" + "=" * 60)
print("ANALYSIS COMPLETE")
print("=" * 60)