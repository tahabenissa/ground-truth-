"""Stage 4: do neighbouring stations improve detection, without more false alarms?

    python scripts/eval_neighbours.py            (about 15 minutes; needs live/data/full-year and live/models)

Five Kansas stations, every official attack, three models compared on the same 2024 runs:

    current      the frozen detector-S fusion in use today (trained on the three Phase 1 sites)
    s_only       detector S alone, retrained with the protocol below
    neighbours   detector S plus the neighbour witness in one fusion, same protocol
    two_witness  the current fusion and a neighbour-only fusion, combined by detect/two_witness.py
    two_witness_first  the same with the first limit (a mild neighbour signal alone raises orange), kept for the record

The protocol keeps the test year unseen.  For each test station H:
    1. Fusion and trust limits are learned on attacks injected in 2023, at the OTHER four stations only
       (their detectors fitted on 2021-2022).
    2. They are judged on 2024 at H (its detectors fitted on 2021-2023).

Offline: nothing is downloaded and the running containers are not touched.  Writes results/neighbours/eval/.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sensorguard import assess as file_mode
from sensorguard import pipeline as pl
from sensorguard.detect import fusion, neighbours, statistical, trust_score
from sensorguard.detect import two_witness as tw
from sensorguard.detect.trust_score import DEWEIGHTED, QUARANTINED, TRUSTED
from sensorguard.eval.runner import Scenario, load_eval_config, scenarios
from sensorguard.eval.trust_eval import load_trust_config
from sensorguard.live.brain import VARIABLES, detector_config, portable
from sensorguard.live.contract import STATIONS
from sensorguard.processing.detector_s.base import load_detector_config
from sensorguard.processing.residuals.reference import apply_reference_residuals
from sensorguard.product import water_balance as wb
from sensorguard.response import policy

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "live" / "data" / "full-year"
MODELS = ROOT / "live" / "models"
OUT = ROOT / "results" / "neighbours" / "eval"
CACHE = ROOT / "live" / "data" / "eval-cache"       # pass 1 is slow; ignored by Git
NEIGHBOUR_FUSION = ROOT / "results" / "neighbours" / "neighbour_fusion.joblib"
SLUGS = [s.slug for s in STATIONS]
S_FEATURES = [f for f in fusion.FEATURES if not f.startswith("m_")]
ALL_FEATURES = S_FEATURES + neighbours.FEATURES
YEARS = {
    "fit": {"train_start": "2021-01-01", "train_end": "2022-12-31",
            "validation_start": "2023-01-01", "validation_end": "2023-12-31"},
    "test": {"train_start": "2021-01-01", "train_end": "2023-12-31",
             "validation_start": "2024-01-01", "validation_end": "2024-12-31"},
}


def read_station(slug: str) -> pd.DataFrame:
    parts = [pd.read_csv(DATA / kind / f"{slug}.csv", parse_dates=["date"]).set_index("date") for kind in ("base", "sensors")]
    frame = pd.concat(parts)[VARIABLES].astype(float)
    return frame.reindex(pd.date_range("2021-01-01", "2024-12-31", freq="D", name="date"))


def shifted(sc: Scenario, year: str) -> Scenario:
    return Scenario(sc.attack, sc.variable, sc.sign, sc.relative_to, f"{year}{sc.onset[4:]}", sc.ramp_days, sc.source_offset_days)


def collect(slug: str) -> dict:
    """Pass 1: score the clean year and every attack, for the fit year and the test year."""
    warnings.filterwarnings("ignore")
    stations = {s: read_station(s) for s in SLUGS}
    station = stations[slug]
    power = joblib.load(MODELS / f"{slug}.joblib").power.reindex(station.index)[VARIABLES]
    median = neighbours.neighbour_median([stations[o] for o in SLUGS if o != slug])
    base_prep = portable(copy.deepcopy(pl.load_config()))
    base_prep["variables"] = {v: s for v, s in base_prep["variables"].items() if v in VARIABLES}
    dcfg = detector_config(load_detector_config())
    tcfg, ecfg = load_trust_config(), load_eval_config()
    days = int(tcfg["fusion"]["persistence_days"])
    grid = scenarios(ecfg)
    out: dict = {"slug": slug}

    for period, split in YEARS.items():
        prep_cfg = {**base_prep, "split": dict(split)}
        prep = pl.prepare(station, power, prep_cfg)
        model = statistical.fit(prep.reference, station, split, dcfg)
        nmodel = neighbours.fit(station, median, split["train_start"], split["train_end"], dcfg)
        keep_from = pd.Timestamp(split["validation_start"]) - pd.Timedelta(days=60)

        def score(series: pd.DataFrame, reference: pd.DataFrame):
            res = statistical.score(model, reference, series)
            x = fusion.features(res.daily, res.params, None, days, reference)
            nres = neighbours.residuals(series, median, nmodel.offset, nmodel.spread)
            nx = neighbours.features(nmodel, nres, res.daily.index, days)
            return res, x[S_FEATURES].join(nx).astype("float32")

        clean_res, clean_x = score(station, prep.reference)
        year = split["validation_start"][:4]
        runs = []
        for sc in grid:
            sc_year = shifted(sc, year)
            attack = pl.inject(station, sc_year.spec(ecfg))
            reference = apply_reference_residuals(attack.series, power, prep.calibration, prep_cfg)
            res, x = score(attack.series, reference)
            ep = attack.episodes[0]
            run = {"scenario": sc_year, "x": x, "y": attack.labels["attacked"].reindex(x.index).astype(bool),
                   "onset": ep.onset, "end": ep.end}
            if period == "test":
                run.update(reference=reference.loc[keep_from:].astype("float32"), replay=res.daily["replay_flag"],
                           episodes=res.episodes, series=attack.series.loc[keep_from:].astype("float32"))
            runs.append(run)
        out[period] = {"clean_x": clean_x, "runs": runs}
        if period == "test":
            out["test_context"] = {"station": station, "power": power, "calibration": prep.calibration, "prep_cfg": prep_cfg,
                                   "clean_reference": prep.reference.loc[keep_from:],
                                   "clean_replay": clean_res.daily["replay_flag"], "clean_episodes": clean_res.episodes,
                                   "latitude": joblib.load(MODELS / f"{slug}.joblib").latitude}
        print(f"[{slug}] {period}: {len(runs)} attacked runs scored", flush=True)
    return out


def learn(train: list[dict], names: list[str], tcfg: dict) -> tuple[fusion.FusionModel, trust_score.Bands]:
    """Fusion and trust limits from the attacks and the clean year of the training stations (2023)."""
    xs, ys = [], []
    for s in train:
        xs.append(s["fit"]["clean_x"]); ys.append(pd.Series(False, index=s["fit"]["clean_x"].index))
        for r in s["fit"]["runs"]:
            xs.append(r["x"]); ys.append(r["y"])
    x, y = pd.concat(xs, ignore_index=True), pd.concat(ys, ignore_index=True)
    model = fusion.fit(x, y, c=float(tcfg["fusion"]["regularization_c"]), feature_names=names)
    tc = tcfg["trust"]
    clean = pd.concat([trust_score.trust_series(model.probability(s["fit"]["clean_x"]), tc["fall_rate"], tc["recovery_rate"])
                       for s in train])
    return model, trust_score.fit_bands(clean, tc["deweight_clean_share"], tc["quarantine_clean_share"])


def one_witness(model: fusion.FusionModel, bands: trust_score.Bands, tc: dict):
    """A single fusion model decides alone."""
    def rule(x: pd.DataFrame):
        trust = trust_score.trust_series(model.probability(x), tc["fall_rate"], tc["recovery_rate"])
        return trust, trust_score.band_series(trust, bands)
    return rule, bands


def two_witnesses(power_model: fusion.FusionModel, power_bands: trust_score.Bands, neighbour_model: fusion.FusionModel,
                  neighbour_bands: trust_score.Bands, others_trust: pd.DataFrame, tc: dict,
                  alone_orange_at: str = QUARANTINED):
    """The rule of detect/two_witness.py.  The other stations are clean: only one station is attacked in each run."""
    shared = tw.shared_weather(others_trust, power_bands)

    def rule(x: pd.DataFrame):
        trust = tw.trust_with_shared_weather(power_model.probability(x), shared, tc["fall_rate"], tc["recovery_rate"])
        power_band = trust_score.band_series(trust, power_bands)
        n_trust = trust_score.trust_series(neighbour_model.probability(x), tc["fall_rate"], tc["recovery_rate"])
        return trust, tw.final_bands(power_band, trust_score.band_series(n_trust, neighbour_bands), alone_orange_at)
    return rule, power_bands


def excuse_only(power_model: fusion.FusionModel, power_bands: trust_score.Bands, shared: pd.Series, tc: dict):
    """Stage 7: the neighbours can only excuse a day of shared weather, never raise an alarm on their own."""
    def rule(x: pd.DataFrame):
        trust = tw.trust_with_shared_weather(power_model.probability(x), shared, tc["fall_rate"], tc["recovery_rate"])
        return trust, trust_score.band_series(trust, power_bands)
    return rule, power_bands


def judge(h: dict, variant: str, rule, bands: trust_score.Bands, tcfg: dict) -> tuple[list[dict], dict]:
    """Pass 2: the whole response chain at the test station, on 2024."""
    ctx, tc, rc, pc = h["test_context"], tcfg["trust"], tcfg["response"], tcfg["product"]
    station, power, lat = ctx["station"], ctx["power"], ctx["latitude"]
    train = station.loc["2021-01-01":"2023-12-31"]
    levels = wb.fit_levels(wb.water_balance(station, lat, pc["window_days"], pc["elevation_m"]).loc[train.index],
                           pc["dry_quantile"], pc["severe_quantile"])
    ref_cal = policy.calibrated_reference(power, ctx["calibration"], ctx["prep_cfg"])
    decide = lambda s: wb.decision_levels(wb.water_balance(s, lat, pc["window_days"], pc["elevation_m"]), levels)
    truth = decide(station)

    def chain(series, x, reference, replay):
        trust, band = rule(x)
        p = None
        w = policy.weights(trust, band, bands)
        imp = policy.implicated(reference.astype(float), replay.astype(bool), rc["implicated_days"], rc["implicated_sd"])
        return p, trust, band, policy.apply(series, ref_cal, w, imp)

    clean_x = h["test"]["clean_x"]
    _, ctrust, cband, cused = chain(station, clean_x, ctx["clean_reference"], ctx["clean_replay"])
    year = "2024"
    changed = decide(cused).loc[year]
    t = truth.loc[year]
    ok = t.notna() & changed.notna()
    actions = policy.actions(ctrust, cband, None, ctx["clean_episodes"], rc["verification_every_days"], ctx["clean_replay"])
    clean = {"station": h["slug"], "variant": variant, "orange_days": int((cband == DEWEIGHTED).sum()),
             "red_days": int((cband == QUARANTINED).sum()), "quarantines": int((actions["action"] == "quarantine").sum()),
             "decision_days_changed": float((changed[ok] != t[ok]).mean()),
             "red_days_in_jan_feb": int((cband.loc["2024-01-01":"2024-02-29"] == QUARANTINED).sum()),
             "not_green_in_demo_window": int((cband.loc["2024-06-15":"2024-09-14"] != TRUSTED).sum())}

    rows = []
    for r in h["test"]["runs"]:
        sc = r["scenario"]
        whole = station.copy()
        whole.loc[r["series"].index] = r["series"].astype(float)
        p, trust, band, used = chain(whole, r["x"], r["reference"], r["replay"])
        onset, end = r["onset"], r["end"]
        worse = lambda levels_: (band.isin(levels_) & ~cband.reindex(band.index).isin(levels_)).loc[onset:end]
        dw, qu = worse((DEWEIGHTED, QUARANTINED)), worse((QUARANTINED,))
        window = slice(onset, min(end + pd.Timedelta(days=int(pc["judge_after_days"])), pd.Timestamp("2024-12-31")))
        c0, c4, tw = decide(whole).loc[window], decide(used).loc[window], truth.loc[window]
        valid = tw.notna() & c0.notna() & c4.notna()
        wrong0, wrong4 = c0[valid] != tw[valid], c4[valid] != tw[valid]
        trusted = (band == TRUSTED).astype(float).rolling(int(pc["window_days"]), min_periods=1).min().astype(bool)
        silent = wrong4 & trusted.reindex(wrong4.index).fillna(True)
        rows.append({"station": h["slug"], "variant": variant, "scenario": sc.name, "attack": sc.attack,
                     "variable": sc.variable, "relative_to": sc.relative_to or "copy",
                     "flagged": bool(dw.any()), "days_to_flag": float((dw[dw].index.min() - onset).days) if dw.any() else np.nan,
                     "quarantined": bool(qu.any()), "days_to_quarantine": float((qu[qu].index.min() - onset).days) if qu.any() else np.nan,
                     "wrong_days_no_defense": float(wrong0.mean()) if valid.any() else np.nan,
                     "wrong_days_defended": float(wrong4.mean()) if valid.any() else np.nan,
                     "wrong_and_trusted": bool(silent.any())})
    return rows, clean


def summarise(runs: pd.DataFrame, clean: pd.DataFrame) -> str:
    table = runs.groupby(["attack", "relative_to", "variant"]).agg(
        episodes=("flagged", "size"), flagged=("flagged", "mean"), median_days_to_flag=("days_to_flag", "median"),
        quarantined=("quarantined", "mean"), median_days_to_red=("days_to_quarantine", "median"),
        wrong_days=("wrong_days_defended", "mean"), wrong_and_trusted=("wrong_and_trusted", "mean")).reset_index()
    overall = runs.groupby("variant").agg(flagged=("flagged", "mean"), quarantined=("quarantined", "mean"),
                                          no_defense=("wrong_days_no_defense", "mean"), defended=("wrong_days_defended", "mean"),
                                          wrong_and_trusted=("wrong_and_trusted", "mean")).reset_index()
    by_var = runs[runs.attack != "replay"].groupby(["variable", "variant"]).agg(flagged=("flagged", "mean"),
                                                                                  quarantined=("quarantined", "mean")).reset_index()
    false = clean.groupby("variant")[["orange_days", "red_days", "red_days_in_jan_feb", "quarantines", "decision_days_changed"]].mean().reset_index()
    return "\n\n".join(["# Neighbours: results on 2024\n\nFive stations, 252 attacks each. Mean of the stations.",
                        "## Overall\n\n" + overall.to_markdown(index=False, floatfmt=".3f"),
                        "## False alarms on clean 2024, per station\n\n" + false.to_markdown(index=False, floatfmt=".3f"),
                        "## Per station, clean 2024\n\n" + clean.to_markdown(index=False, floatfmt=".3f"),
                        "## By attack\n\n" + table.to_markdown(index=False, floatfmt=".3f"),
                        "## By variable (steps and drifts)\n\n" + by_var.to_markdown(index=False, floatfmt=".3f")]) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=4, help="parallel stations (default 4, leaves CPU for the demo)")
    parser.add_argument("--model-only", action="store_true", help="only save the neighbour fusion for the live alert")
    parser.add_argument("--excuse", action="store_true",
                        help="Stage 7: compare only 'current' with the two excuse-only rules, written to results/neighbours/excuse")
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    started = time.perf_counter()
    CACHE.mkdir(parents=True, exist_ok=True)
    missing = [s for s in SLUGS if not (CACHE / f"{s}.joblib").exists()]
    if missing:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for slug, result in zip(missing, pool.map(collect, missing)):
                joblib.dump(result, CACHE / f"{slug}.joblib")
    collected = [joblib.load(CACHE / f"{s}.joblib") for s in SLUGS]
    print(f"pass 1 ready in {(time.perf_counter() - started) / 60:.1f} min", flush=True)

    tcfg = load_trust_config()
    tc = tcfg["trust"]
    if args.excuse:
        final_model = None
    else:
        final_model, final_bands = learn(collected, neighbours.FEATURES, tcfg)     # the live alert learns on all five stations
    if final_model is not None:
        NEIGHBOUR_FUSION.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": final_model, "bands": final_bands}, NEIGHBOUR_FUSION)
    if args.model_only:
        print(f"saved {NEIGHBOUR_FUSION}; limits {final_bands.as_dict()}", flush=True)
        return 0
    frozen = file_mode.load_fusion()["s_only"]
    clean_power_trust = {h["slug"]: trust_score.trust_series(frozen["model"].probability(h["test"]["clean_x"]),
                                                             tc["fall_rate"], tc["recovery_rate"]) for h in collected}
    clean_power_probability = {h["slug"]: frozen["model"].probability(h["test"]["clean_x"]) for h in collected}
    out = ROOT / "results" / "neighbours" / "excuse" if args.excuse else OUT
    all_runs, all_clean, coefficients = [], [], {}
    for h in collected:
        others = [s for s in collected if s["slug"] != h["slug"]]
        if args.excuse:
            trust_now = pd.DataFrame({s["slug"]: clean_power_trust[s["slug"]] for s in others})
            others_p = pd.DataFrame({s["slug"]: clean_power_probability[s["slug"]] for s in others})
            rules = {"current": one_witness(frozen["model"], frozen["bands"], tc),
                     "excuse_trust": excuse_only(frozen["model"], frozen["bands"], tw.shared_weather(trust_now, frozen["bands"]), tc),
                     "excuse_today": excuse_only(frozen["model"], frozen["bands"],
                                                 others_p.gt(0.5).sum(axis=1).ge(tw.SHARED_NEEDED), tc)}
            for variant, (rule, bands) in rules.items():
                rows, clean = judge(h, variant, rule, bands, tcfg)
                all_runs += rows
                all_clean.append(clean)
            print(f"[{h['slug']}] judged", flush=True)
            continue
        learned_s, learned_all, neighbour_only = (learn(others, names, tcfg) for names in (S_FEATURES, ALL_FEATURES, neighbours.FEATURES))
        others_trust = pd.DataFrame({s["slug"]: clean_power_trust[s["slug"]] for s in others})
        rules = {"current": one_witness(frozen["model"], frozen["bands"], tc),
                 "s_only": one_witness(*learned_s, tc),
                 "neighbours": one_witness(*learned_all, tc),
                 "two_witness_first": two_witnesses(frozen["model"], frozen["bands"], *neighbour_only, others_trust, tc,
                                                    alone_orange_at=DEWEIGHTED),
                 "two_witness": two_witnesses(frozen["model"], frozen["bands"], *neighbour_only, others_trust, tc)}
        coefficients[h["slug"]] = {"s_only": learned_s[0].coefficients(), "neighbours": learned_all[0].coefficients(),
                                   "neighbour_only": neighbour_only[0].coefficients()}
        for variant, (rule, bands) in rules.items():
            rows, clean = judge(h, variant, rule, bands, tcfg)
            all_runs += rows
            all_clean.append(clean)
        print(f"[{h['slug']}] judged", flush=True)
    runs, clean = pd.DataFrame(all_runs), pd.DataFrame(all_clean)
    out.mkdir(parents=True, exist_ok=True)
    runs.to_csv(out / "runs.csv", index=False)
    clean.to_csv(out / "clean.csv", index=False)
    (out / "coefficients.json").write_text(json.dumps(coefficients, indent=2) + "\n", encoding="utf-8")
    (out / "summary.md").write_text(summarise(runs, clean), encoding="utf-8")
    print(f"written to {out} in {(time.perf_counter() - started) / 60:.1f} min", flush=True)
    return 0


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    raise SystemExit(main())
