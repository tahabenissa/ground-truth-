"""Change-point detector via binary segmentation of whitened residual series.

The train period is used only to set the CUSUM-style null threshold.  The
detector then scores every test day with the largest whitened CUSUM statistic
across the configured variables.  The first day a threshold is breached is a
candidate change point; episode counting and the PASS/WARN/FAIL status live in
the summary, not in the daily CSV.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, residual_columns, variables as detector_variables

__all__ = ["ChangePointDetector"]


class ChangePointDetector(Detector):
    """Binary segmentation change-point scoring on whitened residual streams."""

    name = "change_point"

    def _train_stats(self, train: pd.DataFrame, cfg: dict, params: dict) -> np.ndarray:
        rows = []
        for v in params["variables"]:
            x = train[params["columns"][v]].astype(float).dropna()
            order = params["order"][v]
            if x.size <= order:
                raise ValueError(f"Change point needs {order + 1} train days for {v}, got {x.size}")
            whitened = stats.whiten(x, np.asarray(params["coef"][v], dtype=float), params["sigma"][v], order).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(whitened, params["slack"])
            rows.append(stats.cusum_stat(up, down))
        return np.max(np.vstack(rows), axis=0)

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(cfg.get("variables", detector_variables(cfg)))
        test_variables = cfg.get("change_point", {}).get("test_variables", variables)
        vars_ = [v for v in test_variables if v in variables]
        if not vars_:
            raise ValueError(f"No configured change-point test variables in {variables}")
        cols = [cfg["residual_variables"][v] for v in vars_]
        train_quantile = float(cfg.get("change_point", {}).get("train_null_quantile", 0.999))
        slack = float(cfg.get("cusum", {}).get("slack", 0.25))
        params: dict = {
            "columns": cols,
            "variables": vars_,
            "order": {},
            "coef": {},
            "sigma": {},
            "slack": slack,
            "threshold": 0.0,
            "train_quantile": train_quantile,
            "train_days": 0,
        }
        for v in vars_:
            col = cfg["residual_variables"][v]
            x = train[col].astype(float).dropna()
            order = int(cfg.get("cusum", {}).get("ar_order", 1))
            if x.size < order + 2:
                raise ValueError(f"Change point needs {order + 2} train days for {v}, got {x.size}")
            coef, sigma = stats.fit_ar(x, order)
            whitened = stats.whiten(x, np.asarray(coef, dtype=float), sigma, order).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(whitened, slack)
            st = stats.cusum_stat(up, down)
            params["order"][v] = order
            params["coef"][v] = [float(c) for c in coef]
            params["sigma"][v] = float(sigma)
            params["train_days"] += int(x.size)
        if params["train_days"] >= 1:
            vals = np.abs(st)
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
        whitened_rows = []
        for v, col in zip(params["variables"], cols):
            x = test[col].to_numpy(dtype=float)
            whitened = stats.whiten(
                test[col],
                np.asarray(params["coef"][v], dtype=float),
                params["sigma"][v],
                params["order"][v],
            ).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(whitened, params["slack"])
            whitened_rows.append(stats.cusum_stat(up, down))
        if whitened_rows:
            stat = np.max(np.vstack(whitened_rows), axis=0)
            out.loc[~any_nan, "score"] = stat
            out.loc[~any_nan & (stat > params["threshold"]), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        out = {}
        for v, col in zip(params["variables"], cols):
            x = test[col].to_numpy(dtype=float)
            whitened = stats.whiten(
                test[col],
                np.asarray(params["coef"][v], dtype=float),
                params["sigma"][v],
                params["order"][v],
            ).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(whitened, params["slack"])
            st = stats.cusum_stat(up, down)
            frame = pd.DataFrame(
                {"score": st, "flag": (st > params["threshold"]).astype(int)},
                index=test.index,
            )
            out[v] = frame
        return out
