"""CUSUM detector over residual series, with optional AR whitening.

Each monitored variable gets its own AR model fitted on train (order from
config).  When ``cusum.ar_whitening`` is true (the default) the train
residuals are whitened with that AR model before CUSUM is accumulated; when it
is false, CUSUM accumulates directly on the standardized residuals (no AR
filter).  A day is flagged once the combined CUSUM statistic exceeds the
configured threshold.

On a NaN day the up/down accumulators HOLD their previous value
(cusum.nan_policy == "hold"): they are not reset to zero and the NaN is not
filled.  The day's score is NaN and its flag is 0 (detector-wide rule: any
monitored variable NaN -> NaN score, flag 0); the held state continues into
the next day.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s import stats
from sensorguard.processing.detector_s.base import Detector, monitored_variables

__all__ = ["CusumDetector"]


class CusumDetector(Detector):
    """CUSUM on AR-whitened train residuals, evaluated on new residual days."""

    name = "cusum"

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(monitored_variables(cfg))
        cols = [cfg["residual_variables"][v] for v in variables]
        cusum_cfg = cfg.get("cusum", {})
        min_train_days = int(cusum_cfg.get("min_train_days_per_variable", 100))
        order_configured = int(cusum_cfg.get("ar_order", 1))
        # Switch in config: false = CUSUM on the raw standardized residuals,
        # no AR filter (AR order 0).  true = whiten with the train AR model.
        whitening = bool(cusum_cfg.get("ar_whitening", True))
        order = order_configured if whitening else 0
        params: dict = {
            "order": {},
            "coef": {},
            "sigma": {},
            "columns": cols,
            "variables": variables,
            "slack": float(cusum_cfg.get("slack", 0.25)),
            "threshold": float(cusum_cfg.get("threshold", 4.0)),
            "ar_whitening": whitening,
        }
        for v, col in zip(variables, cols):
            x = train[col].astype(float)
            if x.size < min_train_days:
                raise ValueError(
                    f"{self.name} needs {min_train_days} complete train days for {v}, got {x.size}"
                )
            coef, sigma = stats.fit_ar(x, order)
            params["order"][v] = int(order)
            params["coef"][v] = [float(c) for c in coef]
            params["sigma"][v] = float(sigma)
        return params

    def score(self, test: pd.DataFrame, params: dict, cfg: dict) -> pd.DataFrame:
        cols = params["columns"]
        variables = params["variables"]
        out = pd.DataFrame(index=test.index, columns=["score", "flag"])
        out["score"] = np.nan
        out["flag"] = 0
        nan_policy = str(cfg.get("cusum", {}).get("nan_policy", "hold"))
        if nan_policy != "hold":
            raise ValueError(f"unsupported cusum.nan_policy: {nan_policy!r}")
        any_nan = test[cols].isna().any(axis=1).to_numpy()
        whitened_rows = []
        for v, col in zip(variables, cols):
            whitened = stats.whiten(test[col], np.asarray(params["coef"][v], dtype=float), params["sigma"][v], params["order"][v])
            up, down = stats.cusum_up_down(whitened.to_numpy(dtype=float), params["slack"])
            whitened_rows.append(stats.cusum_stat(up, down))
        if whitened_rows:
            stat = np.max(np.vstack(whitened_rows), axis=0)
            mask = ~any_nan
            out.loc[mask, "score"] = stat[mask]
            out.loc[mask & (stat > params["threshold"]), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        variables = params["variables"]
        out = {}
        for v, col in zip(variables, cols):
            whitened = stats.whiten(test[col], np.asarray(params["coef"][v], dtype=float), params["sigma"][v], params["order"][v])
            up, down = stats.cusum_up_down(whitened.to_numpy(dtype=float), params["slack"])
            st = stats.cusum_stat(up, down)
            var_nan = test[col].isna().to_numpy()
            st = np.where(var_nan, np.nan, st)
            frame = pd.DataFrame({"score": st, "flag": (st > params["threshold"]).astype(int)}, index=test.index)
            out[v] = frame
        return out
