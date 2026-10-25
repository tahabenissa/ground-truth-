"""Replay detector: block-similarity scorer against all earlier blocks.

A replayed segment is identified as a block of *block_days* that is unusually
similar to an earlier block of the same length.  The similarity threshold is
derived from the train period only, and the same NaN rule applies: if any
monitored variable is NaN in a block, its score is NaN and its flag is 0.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import Detector, residual_columns, variables as detector_variables

__all__ = ["ReplayDetector"]


def _block_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Mean-removed cosine similarity between two flattened block vectors."""
    if not np.isfinite(a).any():
        return 0.0
    if not np.isfinite(b).any():
        return 0.0
    a = a - np.nanmean(a)
    b = b - np.nanmean(b)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom <= 1e-12:
        return 0.0
    return float(np.dot(a, b) / denom)


class ReplayDetector(Detector):
    """Block replay detector using only earlier blocks as the reference set."""

    name = "replay"

    def _blocks(self, x: pd.DataFrame, block_days: int) -> list[np.ndarray]:
        cols = list(x.columns)
        n = x.shape[0]
        out = []
        for start in range(0, n - block_days + 1, block_days):
            chunk = np.column_stack([x[c].to_numpy(dtype=float) for c in cols])
            if not np.isfinite(chunk).all():
                continue
            out.append(chunk)
        return out

    def _signatures(self, x: pd.DataFrame, block_days: int, center: np.ndarray, scale: np.ndarray) -> list[np.ndarray]:
        sigs = []
        for block in self._blocks(x, block_days):
            scaled = (block - center) / np.maximum(scale, 1e-12)
            sigs.append(float(np.mean(scaled)))
        return sigs

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(cfg.get("variables", detector_variables(cfg)))
        cols = [cfg["residual_variables"][v] for v in variables]
        block_days = int(cfg.get("replay", {}).get("block_days", 7))
        quantile = float(cfg.get("replay", {}).get("train_similarity_quantile", 0.999999))
        train = train[cols]
        if train.shape[0] < block_days * 2:
            raise ValueError(f"Replay needs at least {block_days * 2} train days, got {train.shape[0]}")
        center = train.mean(axis=0).to_numpy(dtype=float)
        scale = train.std(axis=0, ddof=1).to_numpy(dtype=float)
        signatures = self._signatures(train, block_days, center, scale)
        sims = [_block_similarity(a, b) for i, a in enumerate(signatures) for b in signatures[i + 1 :]]
        threshold = float(np.quantile(sims, quantile)) if sims else 0.0
        return {
            "columns": cols,
            "variables": variables,
            "block_days": block_days,
            "center": [float(c) for c in center],
            "scale": [float(s) for s in scale],
            "threshold": threshold,
            "min_block_score": float(cfg.get("replay", {}).get("min_block_score", 0.0)),
        }

    def score(self, test: pd.DataFrame, params: dict, cfg: dict) -> pd.DataFrame:
        cols = params["columns"]
        out = pd.DataFrame(index=test.index, columns=["score", "flag"])
        out["score"] = np.nan
        out["flag"] = 0
        block_days = params["block_days"]
        center = np.asarray(params["center"], dtype=float)
        scale = np.asarray(params["scale"], dtype=float)
        threshold = params["threshold"]
        test_blocks = self._blocks(test, block_days)
        if not test_blocks:
            return out
        sigs = []
        for block in test_blocks:
            scaled = (block - center) / np.maximum(scale, 1e-12)
            sigs.append(float(np.mean(scaled)))
        n = test.shape[0]
        block_len = len(test_blocks[0])
        score_array = np.full(n, np.nan, dtype=float)
        scores = []
        for i, sig in enumerate(sigs):
            best = -np.inf
            for earlier in sigs[:i]:
                best = max(best, _block_similarity(sig, earlier))
            scores.append(best if np.isfinite(best) else np.nan)
        for i, block in enumerate(test_blocks):
            start = i * block_days
            if start + block_days <= n:
                score_array[start : start + block_days] = scores[i]
        any_nan = test[cols].isna().any(axis=1)
        out.loc[~any_nan, "score"] = score_array
        out.loc[~any_nan & (score_array > threshold), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        variables = params["variables"]
        out = {}
        for v in variables:
            col = cols[variables.index(v)]
            x = test[col].to_numpy(dtype=float)
            block_days = params["block_days"]
            center = params["center"][cols.index(col)]
            scale = params["scale"][cols.index(col)]
            blocks = self._blocks(test[[col]], block_days)
            st = np.full(test.shape[0], np.nan, dtype=float)
            for i, block in enumerate(blocks):
                start = i * block_days
                if start + block_days <= test.shape[0]:
                    st[start : start + block_days] = _block_similarity(block, np.zeros_like(block))
            frame = pd.DataFrame({"score": st}, index=test.index)
            frame["flag"] = (frame["score"] > params["threshold"]).astype(int)
            out[v] = frame
        return out
