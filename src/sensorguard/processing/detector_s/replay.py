"""Replay detector: block-similarity scorer against all earlier blocks.

A replayed segment is identified as a block of *block_days* that is unusually
similar to an earlier block of the same length.  The similarity threshold is
derived from the train period only, and the same NaN rule applies: if any
monitored variable is NaN in a block, its score is NaN and its flag is 0.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sensorguard.processing.detector_s.base import Detector, monitored_variables

__all__ = ["ReplayDetector"]


def _block_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Mean-removed cosine similarity between two flattened block vectors."""
    a = np.asarray(a, dtype=float).ravel()
    b = np.asarray(b, dtype=float).ravel()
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


def _scale_block(block: np.ndarray, center: np.ndarray, scale: np.ndarray) -> np.ndarray:
    return (block - center) / np.maximum(scale, 1e-12)


class ReplayDetector(Detector):
    """Block replay detector using train history and earlier blocks as references."""

    name = "replay"

    def _blocks(self, x: pd.DataFrame, block_days: int) -> list[tuple[int, np.ndarray]]:
        """Return (start, chunk) pairs for each finite block_days window."""
        cols = list(x.columns)
        n = x.shape[0]
        out: list[tuple[int, np.ndarray]] = []
        for start in range(0, n - block_days + 1, block_days):
            chunk = np.column_stack(
                [x[c].to_numpy(dtype=float)[start : start + block_days] for c in cols]
            )
            if not np.isfinite(chunk).all():
                continue
            out.append((start, chunk))
        return out

    def fit(self, train: pd.DataFrame, cfg: dict) -> dict:
        variables = list(monitored_variables(cfg))
        cols = [cfg["residual_variables"][v] for v in variables]
        block_days = int(cfg.get("replay", {}).get("block_days", 7))
        quantile = float(cfg.get("replay", {}).get("train_similarity_quantile", 0.999999))
        train = train[cols]
        if train.shape[0] < block_days * 2:
            raise ValueError(f"Replay needs at least {block_days * 2} train days, got {train.shape[0]}")
        center = train.mean(axis=0).to_numpy(dtype=float)
        scale = train.std(axis=0, ddof=1).to_numpy(dtype=float)
        train_blocks = [
            _scale_block(chunk, center, scale) for _start, chunk in self._blocks(train, block_days)
        ]
        sims = [
            _block_similarity(a, b)
            for i, a in enumerate(train_blocks)
            for b in train_blocks[i + 1 :]
        ]
        threshold = float(np.quantile(sims, quantile)) if sims else 0.0
        return {
            "columns": cols,
            "variables": variables,
            "block_days": block_days,
            "center": [float(c) for c in center],
            "scale": [float(s) for s in scale],
            "threshold": threshold,
            "min_block_score": float(cfg.get("replay", {}).get("min_block_score", 0.0)),
            # Train-history block vectors used as earlier references at score time.
            "train_blocks": train_blocks,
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
        test_blocks = self._blocks(test[cols], block_days)
        if not test_blocks:
            return out
        # Reference set: all earlier blocks = train history + earlier test blocks.
        earlier = list(params["train_blocks"])
        n = test.shape[0]
        score_array = np.full(n, np.nan, dtype=float)
        for start, chunk in test_blocks:
            scaled = _scale_block(chunk, center, scale)
            best = -np.inf
            for ref in earlier:
                best = max(best, _block_similarity(scaled, ref))
            score = best if np.isfinite(best) else np.nan
            if start + block_days <= n:
                score_array[start : start + block_days] = score
            earlier.append(scaled)
        any_nan = test[cols].isna().any(axis=1)
        mask = ~any_nan.to_numpy()
        out.loc[mask, "score"] = score_array[mask]
        out.loc[mask & (score_array > threshold), "flag"] = 1
        return out

    def per_variable(self, test: pd.DataFrame, params: dict, cfg: dict) -> dict[str, pd.DataFrame]:
        cols = params["columns"]
        variables = params["variables"]
        block_days = params["block_days"]
        center = np.asarray(params["center"], dtype=float)
        scale = np.asarray(params["scale"], dtype=float)
        out = {}
        for v in variables:
            col = cols[variables.index(v)]
            ci = cols.index(col)
            x = test[[col]]
            blocks = self._blocks(x, block_days)
            st = np.full(test.shape[0], np.nan, dtype=float)
            for start, chunk in blocks:
                scaled = _scale_block(chunk, center[ci : ci + 1], scale[ci : ci + 1])
                if start + block_days <= test.shape[0]:
                    st[start : start + block_days] = _block_similarity(scaled, np.zeros_like(scaled))
            frame = pd.DataFrame({"score": st}, index=test.index)
            frame["flag"] = (frame["score"] > params["threshold"]).astype(int)
            out[v] = frame
        return out
