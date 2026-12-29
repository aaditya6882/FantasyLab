"""Tune and train an FPL points prediction model."""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GridSearchCV, PredefinedSplit


ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "features" / "features_all_seasons.parquet"
OUTPUT_DIR = ROOT / "models"
TARGET = "total_points"
FEATURES = [
    "round", "was_home", "is_dgw", "points_mean_5",
    "minutes_mean_5", "xg_mean_5", "xa_mean_5",
]

__all__ = [
    "FEATURES",
    "DATA_PATH",
    "OUTPUT_DIR",
    "TARGET",
    "main",
    "split_by_season",
    "train",
    "train_current_season",
]


def train_current_season(
    data_path=DATA_PATH,
    output_dir=OUTPUT_DIR,
    target_season=None,
):
    """Fit the points regressor on all available data for deployment."""
    data = pd.read_parquet(data_path)
    data = data.dropna(subset=[TARGET])
    features = [name for name in FEATURES if name in data.columns]
    if not features or "points_mean_5" not in features:
        raise ValueError("Dataset is missing the model features")

    seasons = sorted(data["season"].astype(str).unique())
    target = str(target_season) if target_season is not None else (seasons[-1] if seasons else None)
    if target is None:
        raise ValueError("Dataset has no season data")

    fit_data = data[data["season"].astype(str) <= target].copy()
    if fit_data.empty:
        raise ValueError(f"No training rows found through {target}")

    estimator = HistGradientBoostingRegressor(
        learning_rate=0.05,
        max_iter=200,
        max_leaf_nodes=31,
        random_state=42,
    )
    estimator.fit(fit_data[features], fit_data[TARGET])

    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(estimator, output_dir / "points_model.joblib")
    metadata = {
        "target_season": target,
        "training_seasons": sorted(fit_data["season"].astype(str).unique()),
        "training_rows": int(len(fit_data)),
        "features": features,
        "parameters": {
            "learning_rate": 0.05,
            "max_iter": 200,
            "max_leaf_nodes": 31,
        },
    }
    (output_dir / "current_model.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


def split_by_season(data, test_season=None):
    """Keep the newest complete season for testing."""
    data = data.dropna(subset=[TARGET])

    if test_season is None:
        max_round = pd.to_numeric(data["round"], errors="coerce").groupby(data["season"]).max()
        complete = max_round[max_round >= 38].index.astype(str)
        if len(complete) == 0:
            raise ValueError("No complete season found")
        test_season = sorted(complete)[-1]

    seasons = data["season"].astype(str)
    train = data[seasons < test_season]
    test = data[seasons == test_season]
    if train.empty or test.empty:
        raise ValueError(f"Cannot split data using test season {test_season!r}")
    return train, test, test_season


def train(data_path=DATA_PATH, output_dir=OUTPUT_DIR, test_season=None):
    data = pd.read_parquet(data_path)
    train_data, test_data, test_season = split_by_season(data, test_season)
    features = [name for name in FEATURES if name in data.columns]
    if not features or "points_mean_5" not in features:
        raise ValueError("Dataset is missing the model features")

    # Tune on the latest complete training season; earlier seasons are for fitting.
    rounds = pd.to_numeric(train_data["round"], errors="coerce").groupby(train_data["season"]).max()
    complete_seasons = sorted(rounds[rounds >= 38].index.astype(str))
    if len(complete_seasons) < 2:
        raise ValueError("Need an earlier complete season for tuning")
    validation_season = complete_seasons[-1]
    folds = np.where(train_data["season"].astype(str) == validation_season, 0, -1)

    search = GridSearchCV(
        HistGradientBoostingRegressor(random_state=42),
        {
            "learning_rate": [0.05, 0.1],
            "max_iter": [100, 200],
            "max_leaf_nodes": [15, 31],
        },
        scoring="neg_mean_absolute_error",
        cv=PredefinedSplit(folds),
    )
    search.fit(train_data[features], train_data[TARGET])

    predictions = search.predict(test_data[features])
    baseline = test_data["points_mean_5"].fillna(train_data[TARGET].mean())
    results = {
        "test_season": test_season,
        "validation_season": validation_season,
        "best_parameters": search.best_params_,
        "validation_mae": float(-search.best_score_),
        "test_mae": float(mean_absolute_error(test_data[TARGET], predictions)),
        "baseline_mae": float(mean_absolute_error(test_data[TARGET], baseline)),
        "test_r2": float(r2_score(test_data[TARGET], predictions)),
        "baseline_r2": float(r2_score(test_data[TARGET], baseline)),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(search.best_estimator_, output_dir / "points_model.joblib")
    (output_dir / "metrics.json").write_text(json.dumps(results, indent=2) + "\n")
    return results


def main() -> None:
    """Parse command-line options and run model training."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA_PATH)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--test-season")
    parser.add_argument(
        "--target-season",
        help="Fit a deployable model on all available seasons through this season",
    )
    args = parser.parse_args()
    if args.target_season:
        print(
            json.dumps(
                train_current_season(args.data, args.output_dir, args.target_season),
                indent=2,
            )
        )
    else:
        print(json.dumps(train(args.data, args.output_dir, args.test_season), indent=2))


if __name__ == "__main__":
    main()
