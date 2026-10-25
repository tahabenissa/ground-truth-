"""CUSUM detector over AR-whitened residual series.

Each monitored variable gets its own AR model fitted on train (order from
config).  The train residuals are whitened, CUSUM is accumulated, and a day is
flagged once the combined CUSUM statistic exceeds the configured threshold.
NaN variables produce NaN score and flag 0 across the detector.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, residual_columns, variables as detector_variables

__all__ = ["CusumDetector"]


class CusumDetector(Detector):
    """CUSUM on AR-whitened train residuals, evaluated on new residual days."""

    name = "cusum"

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(cfg.get("variables", detector_variables(cfg)))
        cols = [cfg["residual_variables"][v] for v in variables]
        min_train_days = int(cfg.get("cusum", {}).get("min_train_days_per_variable", 100))
        params: dict = {
            "order": {},
            "coef": {},
            "sigma": {},
            "columns": cols,
            "variables": variables,
            "slack": float(cfg.get("cusum", {}).get("slack", 0.25)),
            "threshold": float(cfg.get("cusum", {}).get("threshold", 4.0)),
        }
        for v, col in zip(variables, cols):
            x = train[col].astype(float).dropna()
            if x.size < min_train_days:
                raise ValueError(
                    f"{self.name} needs {min_train_days} complete train days for {v}, got {x.size}"
                )
            coef, sigma = stats.fit_ar(x, int(cfg.get("cusum", {}).get("ar_order", 1)))
            params["order"][v] = int(cfg.get("cusum", {}).get("ar_order", 1))
            params["coef"][v] = [float(c) for c in coef]
            params["sigma"][v] = float(sigma)
        return params

    def score(self, test: pd.DataFrame, params: dict, cfg: dict) -> pd.DataFrame:
        cols = params["columns"]
        variables = params["variables"]
        out = pd.DataFrame(index=test.index, columns=["score", "flag"])
        out["score"] = np.nan
        out["flag"] = 0
        any_nan = test[cols].isna().any(axis=1)
        if any_nan.any():
            out.loc[any_nan, "score"] = np.nan
            out.loc[any_nan, "flag"] = 0
        whitened_rows = []
        for v, col in zip(variables, cols):
            x = test[col].to_numpy(dtype=float)
            whitened = stats.whiten(test[col], np.asarray(params["coef"][v], dtype=float), params["sigma"][v], params["order"][v])
            up, down = stats.cusum_up_down(whitened.to_numpy(dtype=float), params["slack"])
            whitened_rows.append(stats.cusum_stat(up, down))
        if whitened_rows:
            stat = np.max(np.vstack(whitened_rows), axis=0)
            out.loc[~any_nan, "score"] = stat
            out.loc[~any_nan & (stat > params["threshold"]), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        variables = params["variables"]
        out = {}
        for v, col in zip(variables, cols):
            x = test[col].to_numpy(dtype=float)
            whitened = stats.whiten(test[col], np.asarray(params["coef"][v], dtype=float), params["sigma"][v], params["order"][v])
            up, down = stats.cusum_up_down(whitened.to_numpy(dtype=float), params["slack"])
            st = stats.cusum_stat(up, down)
            frame = pd.DataFrame({"score": st, "flag": (st > params["threshold"]).astype(int)}, index=test.index)
            out[v] = frame
        return out
