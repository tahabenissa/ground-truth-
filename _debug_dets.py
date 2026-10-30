"""Debug: CUSUM FAR on clean noise, change-point delay, Mahalanobis spike."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import load_detector_config
from sensorguard.processing.detector_s.cusum import CusumDetector
from sensorguard.processing.detector_s.change_point import ChangePointDetector
from sensorguard.processing.detector_s.mahalanobis import MahalanobisDetector
from sensorguard.processing.detector_s import stats

cfg = load_detector_config()

# 1) CUSUM clean noise FAR with threshold 9
rng = np.random.default_rng(19)
train = pd.DataFrame({c: rng.normal(0.0, 0.2, 300) for c in ["reference_temp_c", "reference_rh_pct", "reference_wind_ms", "reference_solar_mj_m2"]},
                     index=pd.date_range("2021-01-01", periods=300, freq="D"))
test = pd.DataFrame({c: rng.normal(0.0, 0.2, 200) for c in ["reference_temp_c", "reference_rh_pct", "reference_wind_ms", "reference_solar_mj_m2"]},
                    index=pd.date_range("2024-01-01", periods=200, freq="D"))
cfg2 = dict(cfg); cfg2["cusum"] = dict(cfg["cusum"]); cfg2["cusum"]["threshold"] = 9.0
det = CusumDetector()
p = det.fit(train, cfg2)
out = det.score(test, p, cfg2)
print("cusum h=9 clean FAR:", out["flag"].mean(), "stat max:", out["score"].max(), "threshold:", p["threshold"])
# inspect one variable's whitened + up path
col = "reference_temp_c"
w = stats.whiten(test[col], np.asarray(p["coef"]["temp_c"]), p["sigma"]["temp_c"], p["order"]["temp_c"]).to_numpy()
up, down = stats.cusum_up_down(w, p["slack"])
print("whitened mean/std:", w.mean(), w.std(), "coef:", p["coef"]["temp_c"], "sigma:", p["sigma"]["temp_c"])
print("up max:", up.max(), "first up>9 day:", int(np.argmax(up > 9)) if (up > 9).any() else None)

# 2) change point delay
test2 = test.copy()
test2.loc[test2.index[35:], "reference_temp_c"] += 2.0
cp = ChangePointDetector()
p2 = cp.fit(train, cfg)
print("cp threshold:", p2["threshold"])
out2 = cp.score(test2, p2, cfg)
print("cp flags:", int(out2["flag"].sum()), "first flag:", out2.index[out2["flag"] == 1][0] if (out2["flag"] == 1).any() else None)
print("episodes:", cp.episodes(test2, p2, cfg))
# stat trajectory of temp after shift
st_temp = None
for v, c in zip(p2["variables"], p2["columns"]):
    w2 = stats.whiten(test2[c], np.asarray(p2["coef"][v]), p2["sigma"][v], p2["order"][v]).to_numpy()
    u2, d2 = stats.cusum_up_down(w2, p2["slack"])
    s2 = stats.cusum_stat(u2, d2)
    st_temp = s2 if st_temp is None else np.maximum(st_temp, s2)
cross = np.argmax(st_temp > p2["threshold"])
print("cp combined stat > threshold first day:", cross, stat if False else st_temp[cross], "stat at shift day:", st_temp[35], "stat max:", st_temp.max())

# 3) mahalanobis spike scale
train3 = pd.DataFrame({c: rng.normal(0.0, 0.2, 200) for c in ["reference_temp_c", "reference_rh_pct", "reference_wind_ms", "reference_solar_mj_m2"]},
                      index=pd.date_range("2021-01-01", periods=200, freq="D"))
test3 = pd.DataFrame({c: rng.normal(0.0, 0.2, 30) for c in ["reference_temp_c", "reference_rh_pct", "reference_wind_ms", "reference_solar_mj_m2"]},
                     index=pd.date_range("2024-01-01", periods=30, freq="D"))
test3.loc[test3.index[15], "reference_temp_c"] += 3.0
mh = MahalanobisDetector()
p3 = mh.fit(train3, cfg)
out3 = mh.score(test3, p3, cfg)
print("mahal threshold:", p3["threshold"], "score day15:", out3.loc[test3.index[15], "score"], "flag:", out3.loc[test3.index[15], "flag"])
d2 = ((test3.loc[test3.index[15]].to_numpy() - p3["center"]) @ np.linalg.inv(p3["cov"]) * (test3.loc[test3.index[15]].to_numpy() - p3["center"])).sum()
print("d2 day15:", d2, "sqrt:", np.sqrt(d2))
