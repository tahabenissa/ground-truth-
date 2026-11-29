"""The two-witness rule: how NASA POWER and the neighbours decide together.

Each witness can be wrong alone.  NASA POWER is a coarse grid, so a real extreme event opens a gap at every station at
once.  Neighbours can object to a real local change, such as a re-levelled solar sensor.  So:

1. Shared weather.  If at least ``SHARED_NEEDED`` of a station's neighbours are themselves below the de-weight limit
   against NASA POWER on the same day, NASA POWER is the one that disagrees: that day cannot lower this station's trust.
   The test reads only the OTHER stations, so a station cannot excuse itself.
2. The final band:

       red      NASA POWER evidence says quarantine, or the neighbours say quarantine and NASA POWER is at least suspicious
       orange   NASA POWER is suspicious, or the neighbour evidence alone reaches its quarantine level
                (a technician check is requested)
       green    otherwise

So the neighbours alone can ask for a check, but cannot quarantine a station.

The limit of this rule: if most of a group is attacked together in the same way, it looks like shared weather.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .trust_score import DEWEIGHTED, QUARANTINED, TRUSTED, Bands

SHARED_NEEDED = 3


def shared_weather(neighbour_trust: pd.DataFrame, bands: Bands, needed: int = SHARED_NEEDED) -> pd.Series:
    """True on days when enough neighbours are below the de-weight limit against NASA POWER."""
    return neighbour_trust.lt(bands.deweight).sum(axis=1).ge(needed).rename("shared_weather")


def trust_with_shared_weather(p: pd.Series, shared: pd.Series, fall_rate: float, recovery_rate: float,
                              held: np.ndarray | None = None) -> pd.Series:
    """The trust formula, except that a shared-weather day can only keep or raise trust, and a held day changes nothing."""
    excused = shared.reindex(p.index).fillna(False).to_numpy(dtype=bool)
    no_reading = np.zeros(len(p), dtype=bool) if held is None else held
    risk = 0.0
    out = np.empty(len(p))
    for i, pt in enumerate(np.nan_to_num(p.to_numpy(dtype=float), nan=0.0)):
        if not no_reading[i]:
            if pt > risk:
                if not excused[i]:
                    risk += fall_rate * (pt - risk)
            else:
                risk += recovery_rate * (pt - risk)
        out[i] = 1.0 - risk
    return pd.Series(out, index=p.index, name="trust")


def final_band(power_band: str, neighbour_band: str, alone_orange_at: str = QUARANTINED) -> str:
    """``alone_orange_at``: how strong the neighbour evidence must be to raise orange while NASA POWER sees nothing."""
    if power_band == QUARANTINED or (neighbour_band == QUARANTINED and power_band != TRUSTED):
        return QUARANTINED
    if power_band != TRUSTED:
        return DEWEIGHTED
    if neighbour_band == QUARANTINED or (alone_orange_at == DEWEIGHTED and neighbour_band == DEWEIGHTED):
        return DEWEIGHTED
    return TRUSTED


def final_bands(power_band: pd.Series, neighbour_band: pd.Series, alone_orange_at: str = QUARANTINED) -> pd.Series:
    values = [final_band(a, b, alone_orange_at) for a, b in zip(power_band.to_numpy(), neighbour_band.to_numpy())]
    return pd.Series(values, index=power_band.index, name="band")
