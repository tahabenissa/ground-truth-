"""Sandbox exploration (deleted after use): detector S numbers on clean 2024."""
from __future__ import annotations

import sys
from pathlib import Path
import copy

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config, resolve_site_residuals
from sensorguard.processing.detector_s.cusum import CusumDetector
from sensorguard.processing.detector_s.change_point import ChangePointDetector
from sensorguard.processing.detector_s.trend import TrendDetector
from sensorguard.processing.detector_s.replay import ReplayDetector
from sensorguard.processing.detector_s.mahalanobis import MahalanobisDetector

cfg = load_detector_config()
SITES = ["fawn", "azmet", "kansas"]
TRAIN = ("2021-01-01", "2023-12-31")
TEST = ("2024-01-01", "2024-12-31")

DETS = {
    "cusum": CusumDetector(),
    "change_point": ChangePointDetector(),
    "trend": TrendDetector(),
    "replay": ReplayDetector(),
    "mahalanobis": MahalanobisDetector(),
}


def split(df):
    tr = df.loc[TRAIN[0] : TRAIN[1]]
    te = df.loc[TEST[0] : TEST[1]]
    return tr, te


def far(out):
    scored = out["score"].notna()
    if not scored.any():
        return 0.0, 0.0, 0
    flags = int(out.loc[scored, "flag"].sum())
    return flags / int(scored.sum()), scored.mean(), int(scored.sum())


def main():
    print("== trend share of scored 2024 days (fawn) ==")
    df = pd.read_csv(resolve_site_residuals("fawn", cfg), index_col="date", parse_dates=True)
    tr, te = split(df)
    det = TrendDetector()
    p = det.fit(tr, cfg)
    out = det.score(te, p, cfg)
    share = out["score"].notna().mean()
    print(f"fawn trend scored share 2024: {share:.4f} ({int(out['score'].notna().sum())}/366)")
    print("  threshold:", round(p["threshold"], 4), "train_days:", p["train_days"])

    print("\n== highest clean-train replay similarity per site ==")
    for site in SITES:
        df = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
        tr, _ = split(df)
        det = ReplayDetector()
        p = det.fit(tr, cfg)
        sims = []
        blocks = list(det._blocks(tr[p["columns"]], p["block_days"]))
        for i, a in enumerate(blocks):
            for b in blocks[i + 1:]:
                from sensorguard.processing.detector_s.replay import _block_similarity

                sims.append(_block_similarity(a[1], b[1]))
        sims = np.asarray(sims)
        print(f"{site}: train blocks={len(blocks)} pairs={len(sims)} "
              f"max={sims.max():.6f} mean={sims.mean():.6f} threshold={p['threshold']:.6f}")

    print("\n== CUSUM FAR with / without AR whitening, clean 2024 ==")
    for site in SITES:
        df = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
        tr, te = split(df)
        for whiten in (True, False):
            cfg2 = copy.deepcopy(cfg)
            cfg2["cusum"]["ar_whitening"] = whiten
            det = CusumDetector()
            p = det.fit(tr, cfg2)
            out = det.score(te, p, cfg2)
            rate, share, n = far(out)
            print(f"{site} whitening={whiten}: FAR={rate:.4f} scored_share={share:.4f} "
                  f"flags={int(out['flag'].sum())} scored={n} order={list(p['order'].values())}")

    print("\n== all detectors FAR on clean 2024 (whitened CUSUM) ==")
    for site in SITES:
        df = pd.read_csv(resolve_site_residuals(site, cfg), index_col="date", parse_dates=True)
        tr, te = split(df)
        for name, det in DETS.items():
            p = det.fit(tr, cfg)
            out = det.score(te, p, cfg)
            rate, share, n = far(out)
            eps = det.episodes(te, p, cfg) if name == "change_point" else []
            print(f"{site} {name:14s} FAR={rate:.4f} scored_share={share:.4f} "
                  f"flags={int(out['flag'].sum())} scored={n} episodes={len(eps)}")
            for e in eps[:5]:
                print(f"     episode {e}")


if __name__ == "__main__":
    main()
