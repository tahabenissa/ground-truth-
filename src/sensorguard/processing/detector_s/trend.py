"""Mann-Kendall / Sen slope trend detector on rolling windows.

Each monitored variable is scored on the standardized Mann-Kendall z statistic.
The threshold is an empirical quantile of the abs(z) values computed on the
train period only.  NaN variables propagate NaN score and flag 0.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, monitored_variables

__all__ = ["TrendDetector"]


class TrendDetector(Detector):
    """Rolling Mann-Kendall z + Sen slope scorer on train-derived thresholds."""

    name = "trend"

    def _rolling_z(
        self, x: pd.Series, window_days: int, min_train_days: int, max_missing_share: float,
        with_slope: bool = False,
    ) -> tuple[np.ndarray, np.ndarray]:
        x = x.to_numpy(dtype=float)
        n = x.size
        z = np.full(n, np.nan, dtype=float)
        slope = np.full(n, np.nan, dtype=float)
        max_missing_share = float(max_missing_share)
        for t in range(n):
            start = max(0, t - window_days + 1)
            y = x[start : t + 1]
            if y.size < min_train_days:
                continue
            # A window with more missing days than the configured share is not
            # scored.  mann_kendall / sen_slope drop NaNs internally, so a
            # tolerable share of missing days still yields a statistic.
            missing = float(np.isnan(y).sum()) / float(y.size)
            if missing > max_missing_share:
                continue
            _, _, z[t] = stats.mann_kendall(y)
            if with_slope:
                slope[t] = stats.sen_slope(y)
        return z, slope

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(monitored_variables(cfg))
        cols = [cfg["residual_variables"][v] for v in variables]
        trend_cfg = cfg.get("trend", {})
        params = {
            "columns": cols,
            "variables": variables,
            "window_days": int(trend_cfg.get("window_days", 150)),
            "min_train_days": int(trend_cfg.get("min_train_days", 100)),
            "threshold": 0.0,
            "train_quantile": float(trend_cfg.get("train_quantile", 0.99)),
            "train_days": 0,
        }
        max_missing = float(trend_cfg.get("max_missing_share", 0.0))
        window = params["window_days"]
        min_train = params["min_train_days"]
        z_all = []
        for v, col in zip(variables, cols):
            x = train[col].astype(float)
            params["train_days"] += int(x.size)
            z, _ = self._rolling_z(x, window, min_train, max_missing)
            z_all.append(z)
        if z_all:
            vals = np.abs(np.vstack(z_all))
            finite = vals[np.isfinite(vals)]
            params["threshold"] = (
                float(np.quantile(finite, params["train_quantile"])) if finite.size else 0.0
            )
        # Scoring context only (past data, fit unchanged): keep the last
        # window_days of train residuals so the 2024 rolling windows can start
        # with a full history when use_train_history is on.  The threshold
        # above is still derived on the train period only.
        if bool(trend_cfg.get("use_train_history", False)):
            history = {}
            w = window
            for v, col in zip(variables, cols):
                xv = train[col].astype(float).to_numpy(dtype=float)
                history[v] = xv[-w:].copy() if xv.size >= w else xv.copy()
            params["train_history"] = history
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
        trend_cfg = cfg.get("trend", {})
        use_history = bool(trend_cfg.get("use_train_history", False))
        max_missing = float(trend_cfg.get("max_missing_share", 0.0))
        window = params["window_days"]
        min_train = params["min_train_days"]
        z_list = []
        for v, col in zip(params["variables"], cols):
            x = test[col].astype(float).to_numpy(dtype=float)
            hist = None
            if use_history and "train_history" in params:
                hist = params["train_history"][v]
                x = np.concatenate([hist, x])
            z, _ = self._rolling_z(pd.Series(x), window, min_train, max_missing)
            if hist is not None:
                z = z[len(hist) :]
            z_list.append(z)
        if z_list:
            # largest |z| across variables: a downward drift counts as much as an upward one
            z = np.max(np.abs(np.vstack(z_list)), axis=0)
            mask = ~any_nan.to_numpy()
            out.loc[mask, "score"] = z[mask]
            out.loc[mask & (z > params["threshold"]), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        variables = params["variables"]
        trend_cfg = cfg.get("trend", {})
        max_missing = float(trend_cfg.get("max_missing_share", 0.0))
        out = {}
        for v, col in zip(variables, cols):
            x = test[col].astype(float)
            z, slope = self._rolling_z(x, params["window_days"], params["min_train_days"], max_missing,
                                       with_slope=True)
            frame = pd.DataFrame({"z": z, "slope": slope}, index=test.index)
            frame["flag"] = (np.abs(frame["z"]) > params["threshold"]).astype(int)
            out[v] = frame
        return out
