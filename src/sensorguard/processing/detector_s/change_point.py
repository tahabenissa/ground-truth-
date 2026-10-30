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
from scipy.stats import norm

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, monitored_variables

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

    def _variable_stats(
        self, test: pd.DataFrame, params: dict
    ) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Return {variable: (whitened series, cusum statistic)} for the test days."""
        out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for v, col in zip(params["variables"], params["columns"]):
            whitened = stats.whiten(
                test[col],
                np.asarray(params["coef"][v], dtype=float),
                params["sigma"][v],
                params["order"][v],
            ).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(whitened, params["slack"])
            out[v] = (whitened, stats.cusum_stat(up, down))
        return out

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(monitored_variables(cfg))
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
            x = train[col].astype(float)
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
            mask = ~any_nan.to_numpy()
            out.loc[mask, "score"] = stat[mask]
            out.loc[mask & (stat > params["threshold"]), "flag"] = 1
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

    def episodes(
        self, test: pd.DataFrame, params: dict, cfg: dict
    ) -> list[dict]:
        """Group consecutive alarm days into episodes.

        Each episode is a dict with the estimated start date (first flagged
        day, ISO format), end date, number of days, maximum score, the
        variable carrying the maximum score at the episode start, and the
        type: ``"drift"`` when a Mann-Kendall trend on the whitened series
        inside the episode is significant (two-sided normal test at
        ``change_point.drift_alpha``, default 0.05), otherwise ``"step"``.
        """
        alpha = float(cfg.get("change_point", {}).get("drift_alpha", 0.05))
        z_crit = float(norm.ppf(1.0 - alpha / 2.0))
        threshold = float(params["threshold"])
        n = test.shape[0]
        var_stat: dict[str, np.ndarray] = {}
        var_whitened: dict[str, np.ndarray] = {}
        any_nan = np.zeros(n, dtype=bool)
        for v, col in zip(params["variables"], params["columns"]):
            whitened = stats.whiten(
                test[col],
                np.asarray(params["coef"][v], dtype=float),
                params["sigma"][v],
                params["order"][v],
            ).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(whitened, params["slack"])
            st = stats.cusum_stat(up, down)
            var_stat[v] = st
            var_whitened[v] = whitened
            any_nan |= test[col].isna().to_numpy()
        flag = (~any_nan) & (np.max(np.vstack([var_stat[v] for v in params["variables"]]), axis=0) > threshold)
        episodes: list[dict] = []
        t = 0
        while t < n:
            if not flag[t]:
                t += 1
                continue
            start = t
            while t + 1 < n and flag[t + 1]:
                t += 1
            end = t
            window = slice(start, end + 1)
            best_v = max(params["variables"], key=lambda v: var_stat[v][start])
            values = var_whitened[best_v][window]
            values = values[np.isfinite(values)]
            if values.size >= 3:
                _, _, z = stats.mann_kendall(values)
                typ = "drift" if abs(z) > z_crit else "step"
            else:
                typ = "step"
            episodes.append(
                {
                    "start": str(test.index[start].date()),
                    "end": str(test.index[end].date()),
                    "days": int(end - start + 1),
                    "type": typ,
                    "max_score": float(np.nanmax(var_stat[best_v][window])),
                    "variable": best_v,
                }
            )
            t += 1
        return episodes
