"""Random forest, upper-bound reference only (NOT part of the final system).

Same features, same split, same validation attacks and same metrics as
detector M (detect/learned.py), so the two can be compared directly.

A  known attack : RF trained WITH labelled step/drift/replay attacks (train years),
                  tested on the 2024 validation attacks of the same families.
                  -> best score a supervised model can reach.
B  new attack   : leave-one-family-out. RF trained with two families, tested on the
                  third one (never seen). -> shows the supervised model failing.

M is never trained on attacks, so its scores on each family (read from
model_comparison / attack_scenario_metrics written by train_detector_m) are
already "new attack" scores.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from sensorguard.detect.learned import (
    ROOT,
    VARIABLES,
    _attack_cases,
    _fit_preparation,
    _load_config,
    _make_residuals,
    _metric_row,
    _project_context,
    build_window_features,
)

FAMILIES = ("step", "drift", "replay")
# Attack start dates inside the TRAIN years, used only to give the RF positives.
DEFAULT_TRAIN_ONSETS = ("2022-03-01", "2022-09-01", "2023-03-01", "2023-09-01")
METRICS = {
    "roc_auc": "roc_auc",
    "average_precision": "average_precision",
    "recall": "recall_at_clean_threshold",
    "precision": "precision_at_clean_threshold",
    "f1": "f1_at_clean_threshold",
    "false_positive_rate": "false_positive_rate",
}


def _family(case_name: str) -> str:
    for family in FAMILIES:
        if f"_{family}_" in case_name:
            return family
    raise ValueError(f"Famille d'attaque inconnue : {case_name}")


def _case_windows(power, site, preparation, prep_cfg, cases, feature_names, start, end, strict):
    """Feature windows + labels of each attack case, restricted to [start, end]."""
    out = []
    for name, attack in cases:
        residuals = _make_residuals(attack.series, power, preparation, prep_cfg)
        features = build_window_features(
            residuals, attack.series, power, preparation["context_scales"]
        ).reindex(columns=feature_names, fill_value=0.0)
        mask = (features.index >= start) & (features.index <= end)
        y = attack.labels["attacked"].reindex(features.index).fillna(False).astype(int)
        y = y.loc[mask].to_numpy(dtype=int)
        if y.sum() == 0:
            if strict:
                raise ValueError(f"Aucune journée attaquée dans {name}")
            continue
        out.append((name, features.loc[mask].to_numpy(dtype=float), y))
    return out


def run_rf_reference(config_path=None):
    cfg = _load_config(config_path)
    pipeline, *_ = _project_context()
    prep_cfg = pipeline.load_config()
    split = prep_cfg["split"]
    seed = int(cfg.get("random_state", 42))
    quantile = float(cfg["detector"].get("clean_threshold_quantile", 0.99))
    model_dir = ROOT / cfg["detector"].get("model_directory", "results/models_detector_m")
    model_dir.mkdir(parents=True, exist_ok=True)
    train_onsets = cfg.get("rf_reference", {}).get("train_onsets", DEFAULT_TRAIN_ONSETS)
    attack_cfg = cfg["attack_validation"]

    t0, t1 = pd.Timestamp(split["train_start"]), pd.Timestamp(split["train_end"])
    v0, v1 = pd.Timestamp(split["validation_start"]), pd.Timestamp(split["validation_end"])

    # ---- clean windows (same preparation and features as M) ----
    sites, clean_train, clean_val = {}, [], []
    for site in pipeline.sites(prep_cfg):
        station, power, _ = pipeline.load_site(site, prep_cfg)
        prep = _fit_preparation(station, power, prep_cfg, t0, t1)
        prep["context_scales"] = station.loc[t0:t1, VARIABLES].std().replace(0, 1.0)
        residuals = _make_residuals(station, power, prep, prep_cfg)
        features = build_window_features(residuals, station, power, prep["context_scales"])
        clean_train.append(features.loc[(features.index >= t0) & (features.index <= t1)])
        clean_val.append(features.loc[(features.index >= v0) & (features.index <= v1)])
        sites[site] = (station, power, prep)

    train_df = pd.concat(clean_train).sort_index()
    feature_names = train_df.columns[train_df.nunique(dropna=False) > 1].tolist()
    X_clean_train = train_df[feature_names].to_numpy(dtype=float)
    X_clean_val = pd.concat(clean_val)[feature_names].to_numpy(dtype=float)

    # ---- labelled attacks: train years (RF positives) and validation year (test, same as M) ----
    train_cases, val_cases = [], []
    for site, (station, power, prep) in sites.items():
        for onset in train_onsets:
            try:
                cases = _attack_cases(
                    station, site, {**attack_cfg, "onset": onset, "replay_onset": onset}
                )
            except ValueError as error:
                print(f"[SKIP] {site} onset {onset} : {error}")
                continue
            train_cases += _case_windows(
                power, site, prep, prep_cfg, cases, feature_names, t0, t1, strict=False
            )
        val_cases += _case_windows(
            power, site, prep, prep_cfg, _attack_cases(station, site, attack_cfg),
            feature_names, v0, v1, strict=True,
        )
    print(f"[DATA] {len(X_clean_train)} fenêtres propres train, "
          f"{len(train_cases)} cas d'attaque train, {len(val_cases)} cas validation")

    def fit_rf(families):
        positives = [X[y == 1] for name, X, y in train_cases if _family(name) in families]
        Xp = np.vstack(positives)
        X = np.vstack([X_clean_train, Xp])
        y = np.r_[np.zeros(len(X_clean_train)), np.ones(len(Xp))]
        rf = RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, class_weight="balanced_subsample",
            n_jobs=-1, random_state=seed,
        )
        return rf.fit(X, y)

    def evaluate(rf, cases, setting):
        # Same operating point as M: threshold = clean-validation quantile.
        clean_scores = rf.predict_proba(X_clean_val)[:, 1]
        threshold = float(np.quantile(clean_scores, quantile))
        rows = [_metric_row(y, rf.predict_proba(X)[:, 1], threshold) for _, X, y in cases]
        mean = pd.DataFrame(rows).mean()
        row = {"model": "RF", "setting": setting, "n_scenarios": len(rows)}
        row.update({short: float(mean[long]) for short, long in METRICS.items()})
        return row

    results = []
    # A: known attacks (all three families in training, tested on all three)
    results.append(evaluate(fit_rf(set(FAMILIES)), val_cases, "A_known"))
    # B: new attack (one family left out of training, tested only on it)
    for held_out in FAMILIES:
        rf = fit_rf(set(FAMILIES) - {held_out})
        cases = [c for c in val_cases if _family(c[0]) == held_out]
        results.append(evaluate(rf, cases, f"B_new_{held_out}"))

    # ---- M, read from the files written by train_detector_m ----
    comparison_file = model_dir / "model_comparison.csv"
    detail_file = model_dir / "attack_scenario_metrics.csv"
    if comparison_file.is_file() and detail_file.is_file():
        best = str(pd.read_csv(comparison_file).iloc[0]["model"])
        detail = pd.read_csv(detail_file)
        detail = detail[(detail["model"] == best) & (detail["threshold_mode"] == "global")]
        detail["family"] = detail["scenario"].map(_family)

        def m_row(frame, setting):
            row = {"model": f"M ({best})", "setting": setting, "n_scenarios": len(frame)}
            row.update({short: float(frame[long].mean()) for short, long in METRICS.items()})
            return row

        results.append(m_row(detail, "A_known"))  # M: same score whether known or not
        for family in FAMILIES:
            results.append(m_row(detail[detail["family"] == family], f"B_new_{family}"))
    else:
        print("[INFO] M absent : lancez d'abord train_detector_m.py pour la comparaison.")

    table = pd.DataFrame(results)
    out_file = model_dir / "rf_vs_m.csv"
    table.to_csv(out_file, index=False)
    print("\n=== RF vs M (mêmes attaques de validation, même seuil à 1 % de FPR) ===")
    print(table.round(3).to_string(index=False))
    print("\n=== Recall (clé) ===")
    print(table.pivot(index="model", columns="setting", values="recall").round(3))
    print(f"\n[OK] {out_file}")
    return table
