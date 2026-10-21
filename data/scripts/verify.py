"""Vérification des données nettoyées. Usage: python3 verify.py <dossier clean>"""
import sys, glob, os
import pandas as pd, numpy as np
OUT = sys.argv[1]
RANGES = {"temp_c": (-40, 50), "rh_pct": (1, 100), "wind_ms": (0, 40), "precip_mm": (0, 300),
          "solar_mj_m2": (0, 40), "solar_w": (0, 1400)}
fails = 0
def check(name, cond, msg):
    global fails
    print(("  PASS " if cond else "  FAIL ") + msg); fails += (not cond)

for p in sorted(glob.glob(f"{OUT}/*.csv")):
    n = os.path.basename(p); print(n)
    df = pd.read_csv(p); idx = df.columns[0]
    t = pd.to_datetime(df[idx], errors="coerce")
    freq = "15min" if "15min" in n else "D"
    check(n, t.notna().all(), "dates toutes valides")
    check(n, not t.duplicated().any(), "aucune date en double")
    check(n, t.is_monotonic_increasing, "dates triées")
    full = pd.date_range(t.min(), t.max(), freq=freq)
    check(n, len(full) == len(t), f"grille complète ({len(t)} lignes / {len(full)} attendues)")
    check(n, not df.duplicated().any(), "aucune ligne dupliquée")
    for c in df.columns[1:]:
        lo, hi = RANGES[c]; v = df[c].dropna()
        check(n, v.between(lo, hi).all(), f"{c} dans [{lo},{hi}] (min={v.min():.2f}, max={v.max():.2f})")
        pct = df[c].isna().mean() * 100
        check(n, pct < 5, f"{c} NaN restants = {pct:.2f} % (seuil 5 %)")
        check(n, not ((df[c] <= -99) | (df[c] >= 9999)).any(), f"{c} sans valeur sentinelle (-999…)")
    if "rh_pct" in df: check(n, not (df.rh_pct == 0).any(), "aucune HR = 0 (panne capteur)")
print("\nRESULTAT:", "TOUT EST PROPRE ✅" if fails == 0 else f"{fails} PROBLÈME(S) ❌")
sys.exit(1 if fails else 0)
