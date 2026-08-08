from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pandas as pd
import pytest

from synthfinance.downstream.contracts import AccessMode, ParquetMetadata, SealedTestAccessError
from synthfinance.downstream.dataset import build_feature_schema, read_filtered_parquet


def test_filtered_reader_never_materializes_test_and_sentinel_stays_cold(tmp_path: Path) -> None:
    path = tmp_path / "rows.parquet"
    pd.DataFrame({"split": ["train", "validation", "test"], "value": [1.0, 2.0, 999.0]}).to_parquet(
        path, index=False
    )
    touched: list[str] = []

    def sentinel(split: str) -> None:
        if split == "test":
            raise AssertionError("test partition was touched")
        touched.append(split)

    frame = read_filtered_parquet(path, sentinel=sentinel)
    assert isinstance(frame, pd.DataFrame)
    assert frame["split"].tolist() == ["train", "validation"]
    assert touched == ["train", "validation"]


def test_explicit_test_read_is_rejected_before_arrow_scan(tmp_path: Path) -> None:
    path = tmp_path / "rows.parquet"
    pd.DataFrame({"split": ["test"], "value": [1.0]}).to_parquet(path, index=False)
    with pytest.raises(SealedTestAccessError):
        read_filtered_parquet(path, allowed_splits=["test"])


def test_metadata_only_reads_schema_without_values(tmp_path: Path) -> None:
    path = tmp_path / "rows.parquet"
    pd.DataFrame({"split": ["test"], "secret_label": [42.0]}).to_parquet(path, index=False)
    result = read_filtered_parquet(path, mode=AccessMode.METADATA_ONLY)
    assert isinstance(result, ParquetMetadata)
    assert result.columns == ("split", "secret_label")
    assert result.metadata_only_access is True
    assert result.test_value_access is False
    assert result.test_label_access is False


def test_feature_schema_freezes_28_values_25_generated_and_no_targets(tmp_path: Path) -> None:
    values = (
        [f"macro_f{i}__scaled" for i in range(15)]
        + [f"fundamental_f{i}__scaled" for i in range(10)]
        + [f"market_f{i}__scaled" for i in range(3)]
    )
    context = [f"macro_f{i}__observed_mask" for i in range(15)]
    while len(values) + len(context) < 131:
        context.append(f"context_{len(context)}")
    state = tmp_path / "state.json"
    state.write_text(
        json.dumps({"model_value_columns": values, "model_input_columns": values + context}),
        encoding="utf-8",
    )
    schema = build_feature_schema(state)
    assert len(schema.value_feature_names) == 28
    assert len(schema.generated_feature_names) == 25
    assert schema.feature_count == 156
    assert not any("target" in item for item in schema.feature_names)


def test_semantic_schema_hash_is_stable_while_file_sha_covers_serialization(tmp_path: Path) -> None:
    values = (
        [f"macro_f{i}__scaled" for i in range(15)]
        + [f"fundamental_f{i}__scaled" for i in range(10)]
        + [f"market_f{i}__scaled" for i in range(3)]
    )
    model_inputs = values + [f"context_{i}" for i in range(103)]
    compact = tmp_path / "compact.json"
    pretty = tmp_path / "pretty.json"
    payload = {"model_value_columns": values, "model_input_columns": model_inputs}
    compact.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    pretty.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    assert (
        build_feature_schema(compact).semantic_schema_hash
        == build_feature_schema(pretty).semantic_schema_hash
    )
    assert sha256(compact.read_bytes()).hexdigest() != sha256(pretty.read_bytes()).hexdigest()
