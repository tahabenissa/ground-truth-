"""Change-point detector: CUSUM alarms with a train-derived threshold, plus onset dating.

Every configured variable is whitened with an AR model fitted on train, and a
two-sided CUSUM is run on it.  The daily score is the largest CUSUM statistic
across the variables.  Unlike ``CusumDetector`` (fixed threshold from config),
the threshold here is a quantile of the same statistic on the train period, so
it adapts to how noisy each site is.

``episodes`` groups alarm days and dates each change with the classic CUSUM
estimate: the day after the alarming accumulator was last at zero.  That date
is usually well before the first alarm, which is what makes it useful for the
onset-error metric.  Each episode is typed "drift" when a Mann-Kendall trend
inside it is significant, otherwise "step".
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, monitored_variables

__all__ = ["ChangePointDetector"]


class ChangePointDetector(Detector):
    name = "change_point"

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _paths(frame: pd.DataFrame, params: dict) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """{variable: (whitened, up, down)} for every day of *frame*."""
        out = {}
        for v, col in zip(params["variables"], params["columns"]):
            w = stats.whiten(frame[col].astype(float), np.asarray(params["coef"][v], dtype=float),
                             params["sigma"][v], params["order"][v]).to_numpy(dtype=float)
            up, down = stats.cusum_up_down(w, params["slack"])
            out[v] = (w, up, down)
        return out

    @staticmethod
    def _combined(paths: dict) -> np.ndarray:
        return np.max(np.vstack([stats.cusum_stat(up, down) for _w, up, down in paths.values()]), axis=0)

    # ------------------------------------------------------------------ contract

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(monitored_variables(cfg))
        cp_cfg = cfg.get("change_point", {})
        vars_ = [v for v in cp_cfg.get("test_variables", variables) if v in variables]
        if not vars_:
            raise ValueError(f"No configured change-point test variables in {variables}")
        order = int(cfg.get("cusum", {}).get("ar_order", 1))
        params: dict = {
            "columns": [cfg["residual_variables"][v] for v in vars_],
            "variables": vars_,
            "order": {},
            "coef": {},
            "sigma": {},
            "slack": float(cfg.get("cusum", {}).get("slack", 0.25)),
            "train_quantile": float(cp_cfg.get("train_null_quantile", 0.999)),
            "train_days": int(train.shape[0]),
        }
        for v, col in zip(vars_, params["columns"]):
            x = train[col].astype(float)
            if x.notna().sum() < order + 2:
                raise ValueError(f"Change point needs {order + 2} train days for {v}, got {int(x.notna().sum())}")
            coef, sigma = stats.fit_ar(x, order)
            params["order"][v] = order
            params["coef"][v] = [float(c) for c in coef]
            params["sigma"][v] = float(sigma)
        combined = self._combined(self._paths(train, params))
        params["threshold"] = float(np.quantile(combined, params["train_quantile"]))
        return params

    def score(self, test: pd.DataFrame, params: dict, cfg: dict) -> pd.DataFrame:
        stat = self._combined(self._paths(test, params))
        any_nan = test[params["columns"]].isna().any(axis=1).to_numpy()
        out = pd.DataFrame({"score": np.where(any_nan, np.nan, stat),
                            "flag": ((~any_nan) & (stat > params["threshold"])).astype(int)},
                           index=test.index)
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        out = {}
        for v, (_w, up, down) in self._paths(test, params).items():
            st = stats.cusum_stat(up, down)
            out[v] = pd.DataFrame({"score": st, "flag": (st > params["threshold"]).astype(int)}, index=test.index)
        return out

    def episodes(self, test: pd.DataFrame, params: dict, cfg: dict) -> list[dict]:
        """One dict per run of consecutive alarm days.

        ``start`` is the estimated change date (CUSUM onset), ``first_alarm`` the
        first flagged day, ``end`` the last flagged day.  ``variable`` is the one
        carrying the largest statistic at the first alarm.
        """
        alpha = float(cfg.get("change_point", {}).get("drift_alpha", 0.05))
        z_crit = float(norm.ppf(1.0 - alpha / 2.0))
        paths = self._paths(test, params)
        flag = self.score(test, params, cfg)["flag"].to_numpy().astype(bool)
        episodes: list[dict] = []
        n = flag.size
        t = 0
        while t < n:
            if not flag[t]:
                t += 1
                continue
            first = t
            while t + 1 < n and flag[t + 1]:
                t += 1
            last = t
            best_v = max(paths, key=lambda v: stats.cusum_stat(paths[v][1], paths[v][2])[first])
            w, up, down = paths[best_v]
            onset = stats.cusum_onset(up, down, first)
            values = w[onset : last + 1]
            values = values[np.isfinite(values)]
            typ = "step"
            if values.size >= 3:
                _, _, z = stats.mann_kendall(values)
                typ = "drift" if abs(z) > z_crit else "step"
            episodes.append({
                "start": str(test.index[onset].date()),
                "first_alarm": str(test.index[first].date()),
                "end": str(test.index[last].date()),
                "days": int(last - first + 1),
                "type": typ,
                "max_score": float(np.nanmax(stats.cusum_stat(up, down)[first : last + 1])),
                "variable": best_v,
            })
            t += 1
        return episodes
