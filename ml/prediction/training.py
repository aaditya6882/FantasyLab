"""Model definitions and strictly chronological hyperparameter selection."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.prediction.features import model_matrix

MODEL_NAMES = ("ridge", "random_forest", "hist_gradient_boosting")
REFIT_EVERY = 4


def model_candidates(name: str) -> list[dict]:
    if name == "ridge":
        return [{"alpha": alpha} for alpha in (1.0, 10.0)]
    if name == "random_forest":
        return [
            {
                "n_estimators": 24,
                "max_depth": depth,
                "min_samples_leaf": 3,
                "max_samples": 0.5,
            }
            for depth in (None, 12)
        ]
    if name == "hist_gradient_boosting":
        return [
            {"learning_rate": rate, "max_iter": 60, "max_leaf_nodes": 15}
            for rate in (0.05, 0.1)
        ]
    raise ValueError(f"Unknown model: {name}")


def make_model(name: str, parameters: dict, quantile: float | None = None):
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    if name == "ridge":
        return make_pipeline(imputer, StandardScaler(), Ridge(**parameters))
    if name == "random_forest":
        estimator = RandomForestRegressor(
            **parameters, n_jobs=2, random_state=42
        )
    elif name == "hist_gradient_boosting":
        estimator = HistGradientBoostingRegressor(
            **parameters,
            random_state=42,
            **({"loss": "quantile", "quantile": quantile} if quantile is not None else {}),
        )
    else:
        raise ValueError(f"Unknown model: {name}")
    return make_pipeline(imputer, estimator)


def tune_on_season(
    data: pd.DataFrame,
    validation_season: str = "2024-25",
    refit_every: int = REFIT_EVERY,
) -> tuple[dict[str, dict], dict[str, float]]:
    """Select settings on 2024-25 using only earlier rounds at each refit."""
    validation = data[data["season"].eq(validation_season)].copy()
    earlier = data[data["season"].lt(validation_season)]
    rounds = sorted(validation["round"].dropna().astype(int).unique())
    if earlier.empty or not rounds:
        raise ValueError(f"Need earlier data and validation rows for {validation_season}")

    candidates = {name: model_candidates(name) for name in MODEL_NAMES}
    errors = {name: [[] for _ in configs] for name, configs in candidates.items()}
    errors["baseline"] = [[]]
    for offset in range(0, len(rounds), refit_every):
        block_rounds = rounds[offset : offset + refit_every]
        start = block_rounds[0]
        train = data[
            data["season"].lt(validation_season)
            | (data["season"].eq(validation_season) & data["round"].lt(start))
        ].dropna(subset=["total_points"])
        valid = validation[validation["round"].isin(block_rounds)].dropna(subset=["total_points"])
        if train.empty or valid.empty:
            continue
        x_train, x_valid = model_matrix(train), model_matrix(valid)
        y_train = train["total_points"]
        for name, configs in candidates.items():
            for index, parameters in enumerate(configs):
                estimator = make_model(name, parameters)
                estimator.fit(x_train, y_train)
                errors[name][index].extend(
                    np.abs(valid["total_points"].to_numpy() - estimator.predict(x_valid)).tolist()
                )
        baseline = valid["points_mean_5"].fillna(y_train.mean())
        errors["baseline"][0].extend(
            np.abs(valid["total_points"].to_numpy() - baseline.to_numpy()).tolist()
        )

    best_parameters = {}
    validation_mae = {}
    for name, configs in candidates.items():
        scores = [float(np.mean(values)) if values else np.inf for values in errors[name]]
        selected = int(np.argmin(scores))
        best_parameters[name] = configs[selected]
        validation_mae[name] = scores[selected]
    baseline_values = errors["baseline"][0]
    validation_mae["baseline"] = float(np.mean(baseline_values)) if baseline_values else np.inf
    if not np.isfinite(list(validation_mae.values())).any():
        raise ValueError("No validation blocks could be evaluated")
    return best_parameters, validation_mae


def fit_quantile_model(
    train: pd.DataFrame,
    parameters: dict,
    quantile: float,
):
    """Fit a HistGradientBoosting quantile regressor for a prediction interval."""
    estimator = make_model("hist_gradient_boosting", parameters, quantile=quantile)
    estimator.fit(model_matrix(train), train["total_points"])
    return estimator
