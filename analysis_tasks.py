"""Analysis tasks for preparation residuals.

Run from repository root:
    python analysis_tasks.py
"""
from __future__ import annotations

import copy
import shutil
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from sensorguard.processing.calibrate import (
    fit_reference_calibration,
    load_preparation_config,
    make_check_table,
    read_cleaned_daily_table,
    season_labels,
    validation_diagnostics,
)
from sensorguard.processing.residuals.reference import apply_reference_residuals


def _clear_generated_outputs(out_dir: Path) -> None:
    patterns = ("task1_", "task2_", "task3_", "task4_")
    for child in out_dir.iterdir():
        if child.is_file() and child.name.startswith(patterns):
            child.unlink()
        elif child.is_dir() and child.name.startswith(patterns):
            shutil.rmtree(child)


def run(preparation_path="config/preparation.yaml", split_path="config/split.yaml") -> None:
    preparation_path = ROOT / preparation_path
    split_path = ROOT / split_path
    cfg = load_preparation_config(preparation_path, split_path)

    input_dir = ROOT / cfg["input_directory"]
    out_dir = ROOT / cfg["analysis_directory"]
    out_dir.mkdir(parents=True, exist_ok=True)
    _clear_generated_outputs(out_dir)

    sites = cfg["sites"]
    variables = list(cfg["variables"].keys())
    seasons = list(cfg["season_definition"].keys())
    percent = float(cfg["effect_size_percent"])

    site_data = {}
    for site, info in sites.items():
        station = read_cleaned_daily_table(input_dir / info["station_file"])
        power = read_cleaned_daily_table(input_dir / info["power_file"])
        site_data[site] = (station, power)

    years = sorted(
        set().union(*(set(station.index.year) | set(power.index.year) for station, power in site_data.values()))
    )

    checks = pd.read_csv(ROOT / cfg["output_directory"] / "validation_checks.csv")
    task1 = checks[
        (checks["mode"] == "full_train")
        & (checks["residual_family"] == "reference")
        & (checks["status"] == "FAIL")
    ]
    task1 = task1[["site", "variable", "metric", "value"]].sort_values(["site", "variable", "metric"])
    task1.to_csv(out_dir / "task1_full_train_reference_FAILs.csv", index=False)
    print("TASK 1 FAIL count:", len(task1))
    print(task1.to_string(index=False))

    rows = []
    for site, (station, power) in site_data.items():
        for year in years:
            cal = fit_reference_calibration(station, power, cfg, f"{year}-01-01", f"{year}-12-31")
            for var in variables:
                for season in seasons:
                    params = cal["variables"][var]["seasons"][season]
                    rows.append(
                        {
                            "site": site,
                            "year": year,
                            "variable": var,
                            "season": season,
                            "offset": params.get("offset"),
                            "fit_days": params.get("fit_days"),
                        }
                    )
    task2 = pd.DataFrame(rows)
    task2.to_csv(out_dir / "task2_yearly_offsets.csv", index=False)
    print("\nTASK 2 saved")
    for site in sites:
        sub = task2[task2["site"] == site]
        fig, axes = plt.subplots(len(variables), 1, figsize=(10, 2.5 * len(variables)), sharex=True)
        if len(variables) == 1:
            axes = [axes]
        for ax, var in zip(axes, variables):
            for year in years:
                d = sub[(sub["variable"] == var) & (sub["year"] == year)]
                ax.plot(d["season"], d["offset"], marker="o", label=str(year))
            ax.set_title(f"{site} - {var} seasonal offset by year")
            ax.set_ylabel("offset")
            ax.grid(True, alpha=0.3)
            ax.legend()
        axes[-1].set_xlabel("season")
        fig.tight_layout()
        fig.savefig(out_dir / f"task2_offsets_{site}.png", dpi=cfg["plot"]["dpi"])
        plt.close(fig)

    loo_rows = []
    loo_counts = {}
    for held in years:
        counts = {"PASS": 0, "WARN": 0, "FAIL": 0, "NA": 0}
        for site, (station, power) in site_data.items():
            st_train = station.copy()
            pw_train = power.copy()
            mask_year = st_train.index.year == held
            st_train.loc[mask_year, :] = np.nan
            pw_train.loc[mask_year, :] = np.nan
            cal = fit_reference_calibration(
                st_train, pw_train, cfg, str(station.index.min().date()), str(station.index.max().date())
            )
            residual = apply_reference_residuals(station, power, cal, cfg)

            cfg_y = copy.deepcopy(cfg)
            cfg_y["split"] = dict(cfg["split"])
            cfg_y["split"]["validation_start"] = f"{held}-01-01"
            cfg_y["split"]["validation_end"] = f"{held}-12-31"
            diag = validation_diagnostics(residual, station, cfg_y, "full_train", "reference", None)
            for r in diag:
                r["site"] = site
            checks_y = make_check_table(pd.DataFrame(diag), cfg_y)

            labels = season_labels(residual.index, cfg["season_definition"])
            for var in variables:
                vals = residual[var]
                for season in seasons:
                    sel = vals.loc[labels.eq(season) & (residual.index.year == held)].dropna()
                    loo_rows.append(
                        {
                            "held_out_year": held,
                            "site": site,
                            "variable": var,
                            "season": season,
                            "residual_mean": float(sel.mean()) if not sel.empty else float("nan"),
                            "residual_median": float(sel.median()) if not sel.empty else float("nan"),
                            "n": int(sel.size),
                        }
                    )
            for _, r in checks_y.iterrows():
                counts[r["status"]] = counts.get(r["status"], 0) + 1
        loo_counts[held] = counts
        print(f"TASK 3 held-out {held}: {counts}")

    task3 = pd.DataFrame(loo_rows)
    task3.to_csv(out_dir / "task3_loo_seasonal_residuals.csv", index=False)
    counts_df = pd.DataFrame([{"year": y, **loo_counts[y]} for y in years])
    counts_df.to_csv(out_dir / "task3_loo_status_counts.csv", index=False)
    print("\nTASK 3 counts:")
    print(counts_df.to_string(index=False))

    es_rows = []
    for site, (station, power) in site_data.items():
        train_mask = (station.index >= pd.Timestamp(cfg["split"]["train_start"])) & (
            station.index <= pd.Timestamp(cfg["split"]["train_end"])
        )
        st_train = station.loc[train_mask]
        pw_train = power.loc[train_mask]
        cal = fit_reference_calibration(
            st_train, pw_train, cfg, cfg["split"]["train_start"], cfg["split"]["train_end"]
        )
        for var in variables:
            spread = cal["variables"][var]["global"]["spread"]
            mean_station = float(st_train[var].mean())
            transform = cfg["variables"][var]["transform"]
            if transform == "difference":
                effect = (percent / 100.0) * mean_station / spread
            else:
                effect = np.log(1.0 + percent / 100.0) / spread
            es_rows.append(
                {
                    "site": site,
                    "variable": var,
                    "mean_station_train": mean_station,
                    "spread_fitted_train": spread,
                    "effect_size": effect,
                }
            )
    task4 = pd.DataFrame(es_rows)
    task4.to_csv(out_dir / "task4_effect_sizes.csv", index=False)
    print("\nTASK 4:")
    print(task4.to_string(index=False))

    formula_text = (
        "Effect size of a 12 percent bias\n\n"
        "For variables with transform 'difference' (temp_c, rh_pct, solar_mj_m2):\n"
        "  effect_size = (effect_size_percent / 100) * mean(station value over training period) / fitted_spread\n\n"
        "For variables with transform 'log_ratio' (wind_ms, precip_mm):\n"
        "  effect_size = ln(1 + effect_size_percent / 100) / fitted_spread\n\n"
        "fitted_spread = global MAD-based spread from reference calibration fitted on the training period.\n"
        "effect_size_percent is read from config key 'effect_size_percent'.\n"
    )
    (out_dir / "task4_formula.txt").write_text(formula_text, encoding="utf-8")

    print("\nDone. Outputs in", out_dir)


if __name__ == "__main__":
    run()

