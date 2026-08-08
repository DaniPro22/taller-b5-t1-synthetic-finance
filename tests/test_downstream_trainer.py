from __future__ import annotations

import pandas as pd


def test_selection_tie_rule_prefers_fewer_parameters_then_stability_then_id() -> None:
    table = pd.DataFrame(
        {
            "candidate_id": ["large", "small"],
            "primary_mean": [1.0, 1.009],
            "primary_std": [0.0, 0.1],
            "parameter_count": [100, 2],
        }
    )
    best = table.primary_mean.min()
    tied = table[table.primary_mean <= best * 1.01].sort_values(
        ["parameter_count", "primary_std", "candidate_id"]
    )
    assert tied.iloc[0].candidate_id == "small"
