import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.cusum import CusumDetector

rng = np.random.default_rng(0)
n = 60
train = pd.Series(rng.normal(size=n), index=pd.date_range("2021-01-01", periods=n, freq="D"))
test = pd.Series(rng.normal(size=20) + 1.0, index=pd.date_range("2024-01-01", periods=20, freq="D"))

for label, s in [("train", train), ("test", test)]:
    d = s.index.to_series().diff().dropna()
    print(label, "na=", int(s.isna().sum()), "days_ok=", bool((d == 1).all()))

cfg = {
    "variables": ["x"],
    "residual_variables": {"x": "x"},
    "cusum": {"ar_order": 1, "slack": 0.25, "threshold": 4.0},
}

d = CusumDetector()
p = d.fit(train.rename("x").to_frame(), cfg)
print("coef", p["coef"], "sigma", p["sigma"])
s = d.score(test.rename("x").to_frame(), p, cfg)
print(s)
