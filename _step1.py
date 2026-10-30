"""STEP 1: Compute cross-validation thresholds and report FAR."""
from __future__ import annotations
import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config, resolve_site_residuals
from sensorguard.processing.detector_s.cusum import CusumDetector

cfg = load_detector_config()
SITES = ["fawn", "azmet", "kansas"]
TRAIN_YEARS = ["2021", "2022", "2023"]
TEST_YEAR = "2024"
target = 0.01

print("=" * 60)
print("STEP 1: Cross-validation thresholds from train 2021-2023")
print("=" * 60)

print(f"\nfalse_alarm_target = {target}")

cv_scores = {}
for site in SITES:
    df = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
    scores = []
    
    for y in TRAIN_YEARS:
        other_years = [yy for yy in TRAIN_YEARS if yy != y]
        train_df = df[df.index.year.isin(other_years)]
        test_df = df[df.index.year == y]
        
        if train_df.empty or test_df.empty:
            print(f"  {site}: year {y}: skipping")
            continue
        
        det = CusumDetector()
        p = det.fit(train_df, cfg)
        out = det.score(test_df, p, cfg)
        scored = out["score"].notna()
        if scored.any():
            scores.extend(out.loc[scored, "score"].tolist())
    
    cv_scores[site] = scores
    if scores:
        threshold = float(np.quantile(scores, 1 - target))
        print(f"  {site}: {len(scores)} CV scores, threshold at 1-{target:.2f}={threshold:.4f}, "
              f"min={min(scores):.4f}, max={max(scores):.4f}")
    else:
        print(f"  {site}: no CV scores")
        print(f"    (will use original threshold from full-train fit)")

# Now FAR on 2024 with new thresholds
print("\n--- CUSUM FAR on clean 2024 with CV-derived thresholds ---")
for site in SITES:
    df = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
    tr_start = f"{TRAIN_YEARS[0]}-01-01"
    tr_end = f"{TRAIN_YEARS[-1]}-12-31"
    te_start = f"{TEST_YEAR}-01-01"
    te_end = f"{TEST_YEAR}-12-31"
    tr = df.loc[tr_start:tr_end]
    te = df.loc[te_start:te_end]
    
    # Fit on full train 2021-2023
    det = CusumDetector()
    p = det.fit(tr, cfg)
    out = det.score(te, p, cfg)
    scored = out["score"].notna()
    
    # FAR with original threshold
    orig_far = int(out.loc[scored & (out["score"] > p["threshold"]), "flag"].sum()) / int(scored.sum()) if scored.any() else 0
    
    # FAR with CV threshold
    cv_thresh = cv_scores.get(site, [])
    if cv_thresh:
        cv_threshold = float(np.quantile(cv_thresh, 1 - target))
    else:
        # Recompute CV scores
        df2 = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
        cs = []
        for y in TRAIN_YEARS:
            other_years = [yy for yy in TRAIN_YEARS if yy != y]
            td = df2[df2.index.year.isin(other_years)]
            tst = df2[df2.index.year == y]
            if not td.empty and not tst.empty:
                d = CusumDetector()
                pp = d.fit(td, cfg)
                oo = d.score(tst, pp, cfg)
                ss = oo["score"].notna()
                cs.extend(oo.loc[ss, "score"].tolist())
        cv_threshold = float(np.quantile(cs, 1 - target)) if cs else p["threshold"]
    
    new_far = int(out.loc[scored & (out["score"] > cv_threshold), "flag"].sum()) / int(scored.sum()) if scored.any() else 0
    
    n_orig_flags = int(out.loc[scored & (out["score"] > p["threshold"]), "flag"].sum())
    n_new_flags = int(out.loc[scored & (out["score"] > cv_threshold), "flag"].sum())
    
    print(f"  {site}: orig_FAR={orig_far:.4f} ({n_orig_flags} flags), "
          f"CV_threshold={cv_threshold:.4f}, new_FAR={new_far:.4f} ({n_new_flags} flags)")