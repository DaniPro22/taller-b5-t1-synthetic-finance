"""Cross-cutting regression tests for scientific leakage controls."""

from __future__ import annotations

import pandas as pd
import pytest

from synthfinance.data.pit import PITJoinError, pit_asof_join
from synthfinance.data.validation import DataContractError, validate_causal_lineage


def test_filing_is_not_visible_before_its_actual_availability() -> None:
    decisions = pd.DataFrame(
        {
            "ticker": ["UTIL", "UTIL"],
            "decision_timestamp": pd.to_datetime(
                ["2024-03-31T20:00:00Z", "2024-05-02T20:00:00Z"],
                utc=True,
            ),
        }
    )
    filings = pd.DataFrame(
        {
            "ticker": ["UTIL"],
            "period_end": [pd.Timestamp("2024-03-31").date()],
            "available_at_ts": pd.to_datetime(["2024-05-01T21:00:00Z"], utc=True),
            "assets": [100.0],
        }
    )

    joined = pit_asof_join(decisions, filings, by="ticker")

    assert pd.isna(joined.loc[0, "assets"])
    assert joined.loc[1, "assets"] == 100.0


def test_join_rejects_naive_decision_timestamps() -> None:
    decisions = pd.DataFrame({"decision_timestamp": pd.to_datetime(["2024-01-05 21:00:00"])})
    source = pd.DataFrame({"available_at_ts": pd.to_datetime(["2024-01-03T13:30:00Z"], utc=True)})

    with pytest.raises(PITJoinError, match=r"datetime64\[ns, UTC\]"):
        pit_asof_join(decisions, source)


def test_causal_lineage_rejects_future_conditioning_data() -> None:
    lineage = pd.DataFrame(
        {
            "max_available_at_used": pd.to_datetime(["2024-01-06T12:00:00Z"], utc=True),
            "prediction_timestamp": pd.to_datetime(["2024-01-05T21:00:00Z"], utc=True),
        }
    )

    with pytest.raises(DataContractError, match="causal lineage"):
        validate_causal_lineage(lineage)
