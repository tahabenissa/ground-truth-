"""Test-only fixtures and unit tests for the AR helper.

These series are explicitly NOT production data; they are small synthetic
signals used to validate the fitting helpers in
sensorguard.processing.detector_s.stats.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sensorguard.processing.detector_s.stats import fit_ar

# Forced Agg before any pyplot import, matching tests/conftest.py.
import matplotlib  # noqa: E402

matplotlib.use("Agg", force=True)  # noqa: E402


def _daily(index):
    return pd.Series(index=index, dtype=float)


def test_ar1_recovers_known_coefficient():
    """An AR(1) with beta=0.7 and noise sigma=0.4 is recovered on seed 42."""
    rng = np.random.default_rng(42)
    n = 500
    x = np.empty(n, dtype=float)
    x[0] = 0.0
    for t in range(1, n):
        x[t] = 0.7 * x[t - 1] + rng.normal(0.0, 0.4)
    series = pd.Series(x, index=pd.date_range("2021-01-01", periods=n, freq="D"))
    coef, sigma = fit_ar(series, 1)

    assert coef.shape == (1,)
    assert np.isfinite(coef[0])
    assert abs(coef[0] - 0.7) < 0.05, f"AR(1) coefficient {coef[0]:.3f} != 0.7"
    assert np.isfinite(sigma)
    assert 0.3 < sigma < 0.5


def test_order0_returns_empty_coefficients_and_std():
    """Order 0 is the constant model: no lags, sigma is the value std."""
    x = np.linspace(-2.0, 2.0, 50)
    series = pd.Series(x, index=pd.date_range("2021-01-01", periods=len(x), freq="D"))
    coef, sigma = fit_ar(series, 0)

    assert coef.shape == (0,)
    assert np.isfinite(sigma)
    assert abs(sigma - float(np.std(x, ddof=1))) < 1e-12


def test_nan_gaps_do_not_create_fake_lag_pairs():
    """A single NaN must not pair a value before it with a value after it."""
    x = np.ones(20, dtype=float)
    x[10] = np.nan
    series = pd.Series(x, index=pd.date_range("2021-01-01", periods=len(x), freq="D"))

    captured = {}

    def fake_lstsq(X, y, rcond=None):
        captured["shape"] = (X.shape[0], X.shape[1])
        return np.zeros(X.shape[1]), 0.0, 0.0, 0.0

    import numpy as _np

    _np.linalg.lstsq = fake_lstsq
    try:
        fit_ar(series, 1)
    finally:
        _np.linalg.lstsq = _np.linalg.lstsq

    # AR(1): usable rows are t=1..9 before the NaN and t=12..19 after it
    # (t=11 is skipped because its lag x[10] is NaN).  The 20 points therefore
    # yield 17 rows, and no row straddles the NaN gap.
    assert captured.get("shape") == (17, 1), captured
