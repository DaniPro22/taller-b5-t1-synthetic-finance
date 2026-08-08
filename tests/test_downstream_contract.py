from __future__ import annotations

import pytest

from synthfinance.downstream.contracts import (
    AccessMode,
    SealedTestAccessError,
    SplitAccessGuard,
)


def test_default_access_is_train_validation_and_test_is_sealed() -> None:
    guard = SplitAccessGuard()
    assert guard.validate_requested(None, operation="selection") == ("train", "validation")
    with pytest.raises(SealedTestAccessError):
        guard.validate_requested(["test"], operation="fit")
    with pytest.raises(SealedTestAccessError):
        guard.allowed_for_mode(AccessMode.AUTHORIZED_TEST_EVALUATION)


def test_mislabeled_materialized_table_is_rejected() -> None:
    with pytest.raises(SealedTestAccessError):
        SplitAccessGuard().validate_materialized(
            ["train", "test"], ["train"], operation="adversarial fit"
        )


@pytest.mark.parametrize(
    "name",
    ["real_only_test_predictions.parquet", "real_only_test_metrics.json", "test-metrics.json"],
)
def test_test_output_names_are_rejected(name: str) -> None:
    with pytest.raises(SealedTestAccessError):
        SplitAccessGuard().validate_output_path(name)


def test_metadata_only_has_no_row_split_access() -> None:
    guard = SplitAccessGuard()
    assert guard.validate_requested(None, operation="footer", mode=AccessMode.METADATA_ONLY) == ()
