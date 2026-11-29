# Stage 7.4: criteria fixed BEFORE the excuse-only run (29 Nov 2026)

An excuse-only rule (neighbours may only stop a shared-weather day from lowering trust; they never raise an alarm)
is adopted only if, on clean 2024, mean of the five stations:

1. Days not green per station: below 28.8 (today's value).
2. Quarantines per station: at most 0.6.
3. Attacks flagged: at least 67.8 % (today 68.8 %, at most 1 point lost).

Two triggers are tested; if both pass, the one with fewer days not green is kept:
- excuse_trust: at least 3 of the 4 neighbours below the de-weight limit (detect/two_witness.py as written).
- excuse_today: at least 3 of the 4 neighbours with probability above 0.5 on the same day.
