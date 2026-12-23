"""Tests for season-aware regression training safeguards."""

import pandas as pd
import pytest

from ml.training.train_regressor import FEATURES, split_by_season


def test_split_holds_out_latest_complete_season_only() -> None:
    data = pd.DataFrame(
        {
            "season": ["2023-24", "2023-24", "2024-25", "2024-25", "2025-26"],
            "round": [1, 38, 1, 38, 8],
            "total_points": [2, 5, 3, 6, 1],
        }
    )

    train, test, test_season = split_by_season(data)

    assert test_season == "2024-25"
    assert set(train["season"]) == {"2023-24"}
    assert set(test["season"]) == {"2024-25"}


def test_features_use_past_data_not_current_match_results() -> None:
    assert "points_mean_5" in FEATURES
    assert "total_points" not in FEATURES
    assert "minutes" not in FEATURES


def test_split_rejects_missing_complete_season() -> None:
    data = pd.DataFrame(
        {"season": ["2025-26"], "round": [10], "total_points": [4]}
    )

    with pytest.raises(ValueError, match="No complete season"):
        split_by_season(data)
