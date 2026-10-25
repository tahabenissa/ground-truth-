"""Mann-Kendall / Sen slope trend detector on rolling windows.

Each monitored variable is scored on the standardized Mann-Kendall z statistic.
The threshold is an empirical quantile of the abs(z) values computed on the
train period only.  NaN variables propagate NaN score and flag 0.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, residual_columns, variables as detector_variables

__all__ = ["TrendDetector"]


class TrendDetector(Detector):
    """Rolling Mann-Kendall z + Sen slope scorer on train-derived thresholds."""

    name = "trend"

    def _rolling_z(self, x: pd.Series, window_days: int, min_train_days: int) -> tuple[np.ndarray, np.ndarray]:
        x = x.to_numpy(dtype=float)
        n = x.size
        z = np.full(n, np.nan, dtype=float)
        slope = np.full(n, np.nan, dtype=float)
        for t in range(n):
            start = max(0, t - window_days + 1)
            y = x[start : t + 1]
            if y.size < min_train_days:
                continue
            _, _, z[t] = stats.mann_kendall(y)
            slope[t] = stats.sen_slope(y)
        return z, slope

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(cfg.get("variables", detector_variables(cfg)))
        cols = [cfg["residual_variables"][v] for v in variables]
        params = {
            "columns": cols,
            "variables": variables,
            "window_days": int(cfg.get("trend", {}).get("window_days", 150)),
            "min_train_days": int(cfg.get("trend", {}).get("min_train_days", 100)),
            "threshold": 0.0,
            "train_quantile": float(cfg.get("trend", {}).get("train_quantile", 0.99)),
            "train_days": 0,
        }
        z_all = []
        for v, col in zip(variables, cols):
            x = train[col].astype(float).dropna()
            params["train_days"] += int(x.size)
            window = params["window_days"]
            min_train = params["min_train_days"]
            z, _ = self._rolling_z(x, window, min_train)
            z_all.append(z)
        if z_all:
            vals = np.abs(np.vstack(z_all))
            params["threshold"] = float(np.quantile(vals, params["train_quantile"]))
        return params

    def score(self, test: pd.DataFrame, params: dict, cfg: dict) -> pd.DataFrame:
        cols = params["columns"]
        out = pd.DataFrame(index=test.index, columns=["score", "flag"])
        out["score"] = np.nan
        out["flag"] = 0
        any_nan = test[cols].isna().any(axis=1)
        if any_nan.any():
            out.loc[any_nan, "score"] = np.nan
            out.loc[any_nan, "flag"] = 0
        z_list = []
        for v, col in zip(params["variables"], cols):
            x = test[col].astype(float).dropna()
            z, _ = self._rolling_z(x, params["window_days"], params["min_train_days"])
            z_list.append(z)
        if z_list:
            z = np.max(np.vstack(z_list), axis=0)
            out.loc[~any_nan, "score"] = z
            out.loc[~any_nan & (np.abs(z) > params["threshold"]), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        variables = params["variables"]
        out = {}
        for v, col in zip(variables, cols):
            x = test[col].astype(float).dropna()
            z, slope = self._rolling_z(x, params["window_days"], params["min_train_days"])
            frame = pd.DataFrame({"z": z, "slope": slope}, index=test.index)
            frame["flag"] = (np.abs(frame["z"]) > params["threshold"]).astype(int)
            out[v] = frame
        return out
