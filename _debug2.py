"""Debug step by step."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config
from sensorguard.processing.detector_s.cusum import CusumDetector
from sensorguard.processing.detector_s.change_point import ChangePointDetector
from sensorguard.processing.detector_s import stats

cfg = load_detector_config()
rng = np.random.default_rng(19)
cols = ["reference_temp_c", "reference_rh_pct", "reference_wind_ms", "reference_solar_mj_m2"]
train = pd.DataFrame({c: rng.normal(0.0, 0.2, 300) for c in cols},
                     index=pd.date_range("2021-01-01", periods=300, freq="D"))
test = pd.DataFrame({c: rng.normal(0.0, 0.2, 200) for c in cols},
                    index=pd.date_range("2024-01-01", periods=200, freq="D"))

cfg2 = dict(cfg); cfg2["cusum"] = dict(cfg["cusum"]); cfg2["cusum"]["threshold"] = 9.0
det = CusumDetector()
p = det.fit(train, cfg2)
print("order:", p["order"])
print("coef:", p["coef"])
print("sigma:", p["sigma"])
for v, c in zip(p["variables"], p["columns"]):
    w = stats.whiten(test[c], np.asarray(p["coef"][v], dtype=float), p["sigma"][v], p["order"][v]).to_numpy(dtype=float)
    wf = w[np.isfinite(w)]
    up, down = stats.cusum_up_down(w, p["slack"])
    st = stats.cusum_stat(up, down)
    print(f"{v}: whitened mean={wf.mean():.4f} std={wf.std():.4f} up_max={up.max():.3f} stat_max={st.max():.3f} first>9={int(np.argmax(st > 9)) if (st > 9).any() else None}")

cp = ChangePointDetector()
p2 = cp.fit(train, cfg)
print("cp threshold:", p2["threshold"])
for v in p2["variables"]:
    i = p2["variables"].index(v)
    x = train[p2["columns"][i]].astype(float).dropna()
    w = stats.whiten(x, np.asarray(p2["coef"][v], dtype=float), p2["sigma"][v], p2["order"][v]).to_numpy(dtype=float)
    u, d = stats.cusum_up_down(w, p2["slack"])
    st = stats.cusum_stat(u, d)
    print(f"cp train {v}: stat max={st.max():.3f} quantile999={np.quantile(np.abs(st), 0.999):.3f}")
