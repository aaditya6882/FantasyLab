"""Tune, walk-forward test, and write optimizer-ready prediction files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

from src.ml.data_loading import load_seasons
from src.ml.preprocessing import build_features, model_matrix
from src.ml.model_training import (
    MODEL_NAMES,
    REFIT_EVERY,
    fit_quantile_model,
    make_model,
    tune_on_season,
)

RAW_ROOT = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "models"
TARGET_SEASON = "2026-27"
VALIDATION_SEASON = "2025-26"

__all__ = [
    "main",
    "metrics_by_gameweek",
    "run_evaluation",
    "walk_forward_predict",
]


def _json_safe(value):
    """Convert NumPy scalars and undefined correlations into JSON-safe values."""
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def walk_forward_predict(
    data: pd.DataFrame,
    season: str,
    parameters: dict[str, dict],
    refit_every: int = REFIT_EVERY,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Refit at each four-gameweek boundary and predict only unseen rounds."""
    target = data[data["season"].eq(season)].copy()
    rounds = sorted(target["round"].dropna().astype(int).unique())
    if not rounds:
        raise ValueError(f"No data found for test season {season}")
    predictions = []
    for offset in range(0, len(rounds), refit_every):
        block_rounds = rounds[offset : offset + refit_every]
        start = block_rounds[0]
        train = data[
            data["season"].lt(season)
            | (data["season"].eq(season) & data["round"].lt(start))
        ].dropna(subset=["total_points"])
        test = target[target["round"].isin(block_rounds)].dropna(subset=["total_points"]).copy()
        if train.empty or test.empty:
            continue

        x_train, x_test = model_matrix(train), model_matrix(test)
        y_train = train["total_points"]
        test["baseline"] = test["points_mean_5"].fillna(y_train.mean()).to_numpy()
        for name in MODEL_NAMES:
            estimator = make_model(name, parameters[name])
            estimator.fit(x_train, y_train)
            test[name] = estimator.predict(x_test)

        quantile_parameters = parameters["hist_gradient_boosting"]
        lower = fit_quantile_model(train, quantile_parameters, 0.1)
        upper = fit_quantile_model(train, quantile_parameters, 0.9)
        lower_prediction = lower.predict(x_test)
        upper_prediction = upper.predict(x_test)
        test["lower_bound"] = np.minimum(lower_prediction, upper_prediction)
        test["upper_bound"] = np.maximum(lower_prediction, upper_prediction)
        predictions.append(test)
    if not predictions:
        raise ValueError(f"No walk-forward test blocks could be evaluated for {season}")
    return pd.concat(predictions, ignore_index=True), target


def _rank_correlation(frame: pd.DataFrame, prediction: str) -> float:
    return float(frame[prediction].corr(frame["total_points"], method="spearman"))


def metrics_by_gameweek(
    predictions: pd.DataFrame,
    selected_model: str,
) -> pd.DataFrame:
    """Calculate all-player and actually-played metrics for every gameweek."""
    records = []
    prediction_columns = ["baseline", *MODEL_NAMES]
    for (season, round_number), group in predictions.groupby(["season", "round"], sort=True):
        played = group[group["minutes"] > 0]
        record = {"season": season, "round": int(round_number)}
        for model in prediction_columns:
            record[f"{model}_mae_all"] = float(
                mean_absolute_error(group["total_points"], group[model])
            )
            record[f"{model}_rmse_all"] = float(
                np.sqrt(mean_squared_error(group["total_points"], group[model]))
            )
            record[f"{model}_spearman_all"] = _rank_correlation(group, model)
            record[f"{model}_mae_played"] = (
                float(mean_absolute_error(played["total_points"], played[model]))
                if not played.empty else np.nan
            )
            record[f"{model}_rmse_played"] = (
                float(np.sqrt(mean_squared_error(played["total_points"], played[model])))
                if not played.empty else np.nan
            )
            record[f"{model}_spearman_played"] = (
                _rank_correlation(played, model) if len(played) > 1 else np.nan
            )

            top_all = group.nlargest(20, model)
            top_played = played.nlargest(20, model)
            record[f"{model}_top20_actual_all"] = float(top_all["total_points"].mean())
            record[f"{model}_top20_actual_played"] = (
                float(top_played["total_points"].mean()) if not top_played.empty else np.nan
            )

        record["coverage_10_90_all"] = float(
            group["total_points"].between(group["lower_bound"], group["upper_bound"]).mean()
        )
        record["coverage_10_90_played"] = (
            float(
                played["total_points"].between(
                    played["lower_bound"], played["upper_bound"]
                ).mean()
            ) if not played.empty else np.nan
        )
        record["selected_model"] = selected_model
        records.append(record)
    return pd.DataFrame(records)


def run_evaluation(
    raw_root: Path = RAW_ROOT,
    output_dir: Path = OUTPUT_DIR,
    target_season: str | None = None,
    validation_season: str | None = None,
) -> dict:
    """Tune on a previous season and walk-forward test the current season."""
    seasons = load_seasons(raw_root)
    features = build_features(seasons)
    available_seasons = sorted(features["season"].dropna().astype(str).unique())
    if not available_seasons:
        raise ValueError("No season data could be loaded")
    target = target_season or available_seasons[-1]
    validation = validation_season
    if validation is None:
        earlier = [season for season in available_seasons if season < target]
        if not earlier:
            raise ValueError(f"Need an earlier season before {target}")
        validation = earlier[-1]
    parameters, validation_mae = tune_on_season(features, validation)
    selected_model = min(validation_mae, key=validation_mae.get)
    predictions, _ = walk_forward_predict(features, target, parameters)
    metrics = metrics_by_gameweek(predictions, selected_model)

    output_dir.mkdir(parents=True, exist_ok=True)
    prediction_path = output_dir / f"predictions_{target}.csv"
    metric_path = output_dir / f"evaluation_{target}.csv"
    summary_path = output_dir / f"summary_{target}.json"
    final = predictions[
        [
            "season", "round", "player_code", "name", "position",
            "fixture_count", "lower_bound", "upper_bound",
        ]
    ].copy()
    final["expected_points"] = predictions[selected_model].to_numpy()
    final.rename(columns={"fixture_count": "fixtures"}, inplace=True)
    final = final[
        [
            "season", "round", "player_code", "name", "position", "fixtures",
            "expected_points", "lower_bound", "upper_bound",
        ]
    ].sort_values(["round", "player_code"])
    final.to_csv(prediction_path, index=False)
    metrics.to_csv(metric_path, index=False)

    summary = {
        "validation_season": validation,
        "test_season": target,
        "validation_mae": validation_mae,
        "selected_expected_points_model": selected_model,
        "best_parameters": parameters,
        "quantile_interval": [0.1, 0.9],
        "quantile_coverage_all": float(metrics["coverage_10_90_all"].mean()),
        "quantile_coverage_played": float(metrics["coverage_10_90_played"].mean()),
        "per_model": {},
        "artifacts": {
            "predictions": str(prediction_path),
            "gameweek_metrics": str(metric_path),
        },
    }
    for model in ("baseline", *MODEL_NAMES):
        summary["per_model"][model] = {
            "mae_all": float(mean_absolute_error(predictions["total_points"], predictions[model])),
            "rmse_all": float(
                np.sqrt(mean_squared_error(predictions["total_points"], predictions[model]))
            ),
            "spearman_mean_per_gameweek": float(metrics[f"{model}_spearman_all"].mean()),
            "mae_played": float(
                mean_absolute_error(
                    predictions.loc[predictions["minutes"] > 0, "total_points"],
                    predictions.loc[predictions["minutes"] > 0, model],
                )
            ),
            "rmse_played": float(
                np.sqrt(
                    mean_squared_error(
                        predictions.loc[predictions["minutes"] > 0, "total_points"],
                        predictions.loc[predictions["minutes"] > 0, model],
                    )
                )
            ),
            "spearman_mean_per_gameweek_played": float(
                metrics[f"{model}_spearman_played"].mean()
            ),
            "top20_actual_mean_all": float(metrics[f"{model}_top20_actual_all"].mean()),
            "top20_actual_mean_played": float(
                metrics[f"{model}_top20_actual_played"].mean()
            ),
        }
    safe_summary = _json_safe(summary)
    summary_path.write_text(json.dumps(safe_summary, indent=2, allow_nan=False) + "\n")
    return safe_summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, default=RAW_ROOT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--target-season", default=None)
    parser.add_argument("--validation-season", default=None)
    args = parser.parse_args()
    print(
        json.dumps(
            run_evaluation(
                args.raw_root,
                args.output_dir,
                args.target_season,
                args.validation_season,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
