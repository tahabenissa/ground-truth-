"""The rain check: a gauge that stays dry while its close neighbours get real rain.

Detector S does not watch rain, because its residual is undefined on dry days.  Yet the real tampering cases target the
rain gauge, for example by covering it.  This rule needs no model:

    strike   both close neighbours got at least WET_MM, and this gauge read under DRY_MM
    alarm    at least STRIKES strikes in the last WINDOW_DAYS days

The rule was chosen on the clean 2021-2023 data only.  One strike is not enough: honest gauges produced 3 of them in
those years, from very local rain or a blocked gauge.  Only stations with two close neighbours are covered; Rock Springs
and Clay are too far from the others (47 and 53 km) for rain to be comparable.
"""

from __future__ import annotations

import pandas as pd

WET_MM = 5.0
DRY_MM = 0.5
STRIKES = 2
WINDOW_DAYS = 30

CLOSE_NEIGHBOURS = {
    "manhattan": ("rocky-ford", "ashland"),
    "rocky-ford": ("manhattan", "ashland"),
    "ashland": ("manhattan", "rocky-ford"),
}


def strikes(own: pd.Series, neighbours: list[pd.Series]) -> pd.Series:
    """Days when every close neighbour was wet and this gauge read dry.  A missing value is never a strike."""
    frame = pd.concat(neighbours, axis=1).reindex(own.index)
    wet = frame.ge(WET_MM).all(axis=1)
    return (wet & own.lt(DRY_MM)).rename("strike")


def alarms(strike: pd.Series, needed: int = STRIKES, window_days: int = WINDOW_DAYS) -> pd.Series:
    """True on every day with enough recent strikes.  Uses that day and earlier days only."""
    return strike.astype(int).rolling(window_days, min_periods=1).sum().ge(needed).rename("rain_alarm")
