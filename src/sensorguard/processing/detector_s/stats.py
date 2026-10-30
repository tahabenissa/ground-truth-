"""Shared linear algebra, AR whitening and CUSUM helpers.

Only numpy/scipy, deterministic, no random numbers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def fit_ar(series: pd.Series, order: int) -> tuple[np.ndarray, float]:
    """Fit AR(order) on the train series and return (coefficients, residual std).

    Coefficients are ordered so that the lag-1 coefficient is first.  For
    order=0 the coefficients are empty and the residual std is the std of the
    observed values (the constant model).  No NaN is dropped before the lag
    matrix is built: only rows where the target and every lag are finite and the
    input dates are consecutive daily values contribute to the least squares
    problem.
    """
    order = int(order)
    if order < 0:
        raise ValueError(f"AR order must be >= 0, got {order}")
    x = series.to_numpy(dtype=float)
    n = x.size
    if n < 2:
        return np.array([], dtype=float), 1.0

    # Consecutive daily dates are a requirement for a lag model.
    diffs = series.index.to_series().diff().dropna().dt.days
    if len(diffs) > 0 and bool((diffs != 1).any()):
        raise ValueError("Residual dates are not consecutive daily values")

    valid = np.isfinite(x)
    if order == 0:
        rows = np.arange(n)
        target_ok = valid
    else:
        rows = []
        for t in range(order, n):
            if valid[t] and all(valid[t - i] for i in range(1, order + 1)):
                rows.append(t)
        target_ok = np.zeros(n, dtype=bool)
        if rows:
            target_ok[rows] = True

    if order == 0:
        yy = x[target_ok]
        sigma = float(np.std(yy, ddof=1)) if yy.size > 1 else 1.0
        return np.array([], dtype=float), sigma

    rows_arr = np.asarray(rows, dtype=int)
    lag = np.arange(1, order + 1)
    X = x[rows_arr[:, None] - lag[None, :]]
    yy = x[rows_arr]

    coef, _, _, _ = np.linalg.lstsq(X, yy, rcond=None)
    resid = yy - X @ coef
    sigma = float(np.std(resid, ddof=1)) if resid.size > 1 else 1.0
    if not np.isfinite(sigma) or sigma <= 0:
        sigma = 1.0
    return np.asarray(coef, dtype=float), sigma



def whiten(series: pd.Series, ar_coef: np.ndarray, sigma: float, order: int) -> pd.Series:
    """Whitened residuals aligned to *series*; NaN where prediction is undefined."""
    x = series.to_numpy(dtype=float)
    n = x.size
    out = np.full(n, np.nan, dtype=float)
    if not np.isfinite(sigma) or sigma <= 0:
        return pd.Series(out, index=series.index, name=series.name)
    if order == 0:
        # constant shift is the mean removed from the train window; for test days
        # the model has no drift, so only the first value can be estimated.
        out[:] = x
        return pd.Series(out, index=series.index, name=series.name)
    coef = ar_coef
    for t in range(order, n):
        prev = x[t - order : t]
        if np.isfinite(prev).all():
            out[t] = x[t] - float(prev @ coef)
    return pd.Series(out, index=series.index, name=series.name)


def cusum_up_down(whitened: np.ndarray, slack: float) -> tuple[np.ndarray, np.ndarray]:
    """Return upward and downward CUSUM arrays for a whitened zero-mean series.

    A NaN observation HOLDS the accumulators: up[t] = up[t-1] and
    down[t] = down[t-1].  The state is never reset to zero and the NaN is
    never filled or interpolated; the caller writes NaN score / flag 0 for
    NaN days and lets the held state continue into the next day.
    """
    n = whitened.size
    up = np.zeros(n, dtype=float)
    down = np.zeros(n, dtype=float)
    for t in range(n):
        if not np.isfinite(whitened[t]):
            if t > 0:
                up[t] = up[t - 1]
                down[t] = down[t - 1]
            continue
        up[t] = max(0.0, up[t - 1] + whitened[t] - slack) if t > 0 else max(0.0, whitened[t] - slack)
        down[t] = min(0.0, down[t - 1] - whitened[t] - slack) if t > 0 else min(0.0, -whitened[t] - slack)
    return up, down


def cusum_stat(up: np.ndarray, down: np.ndarray) -> np.ndarray:
    return np.maximum(up, -down)

def mann_kendall(x: np.ndarray) -> tuple[float, float, float]:
    """Mann-Kendall S, variance and standardized z for an array of values.

    NaNs are removed before calculation.  Returns (S, variance, z), where z is
    the standardized Mann-Kendall statistic (0 when S == 0 or variance == 0).
    """
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = x.size
    if n < 3:
        return 0.0, 0.0, 0.0
    s = 0.0
    for i in range(n - 1):
        s += float(np.sum(np.sign(x[i + 1 :] - x[i])))
    denominator = n * (n - 1) * (2 * n + 5)
    tie_groups = []
    unique, counts = np.unique(x, return_counts=True)
    for count in counts:
        if count > 1:
            tie_groups.append(count * (count - 1) * (2 * count + 5))
    if tie_groups:
        denominator -= float(sum(tie_groups))
    variance = denominator / 18.0 if denominator > 0 else 0.0
    if s == 0:
        z = 0.0
    elif s > 0:
        z = (s - 1.0) / np.sqrt(variance) if variance > 0 else 0.0
    else:
        z = (s + 1.0) / np.sqrt(variance) if variance > 0 else 0.0
    return float(s), float(variance), float(z)


def sen_slope(x: np.ndarray) -> float:
    """Sen's slope estimator for a 1-D vector."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = x.size
    if n < 2:
        return 0.0
    slopes = []
    for i in range(n - 1):
        for j in range(i + 1, n):
            slopes.append((x[j] - x[i]) / (j - i))
    if not slopes:
        return 0.0
    slopes.sort()
    idx = (n * (n - 1)) // 2
    if idx % 2 == 0:
        return float(np.mean([slopes[idx // 2], slopes[idx // 2 - 1]]))
    return float(slopes[idx // 2])
