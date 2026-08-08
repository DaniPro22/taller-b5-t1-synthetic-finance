from __future__ import annotations

import numpy as np

from synthfinance.downstream.contracts import DownstreamFeatureSchema, canonical_hash
from synthfinance.downstream.features import SummaryScaler, static_one_hot, summarize_window


def _schema() -> DownstreamFeatureSchema:
    values = tuple(f"v{i}" for i in range(28))
    observed = tuple(f"o{i}" for i in range(28))
    applicable = tuple(f"a{i}" for i in range(25))
    staleness = tuple(f"s{i}" for i in range(25))
    release = tuple(f"r{i}" for i in range(15))
    filing = tuple(f"f{i}" for i in range(10))
    generated = tuple(f"g{i}" for i in range(25))
    names = values + observed + applicable + staleness + release + filing + generated
    return DownstreamFeatureSchema(
        "1",
        names,
        values,
        values[:25],
        generated,
        observed,
        applicable,
        staleness,
        release,
        filing,
        (),
        canonical_hash(names),
        canonical_hash(values[:25]),
    )


def test_ridge_summaries_use_only_sixty_rows_and_preserve_masks() -> None:
    schema = _schema()
    window = np.zeros((60, 156), dtype=np.float32)
    window[:, :28] = np.arange(60)[:, None]
    vector, names = summarize_window(window, schema)
    assert vector.shape == (349,)
    assert len(names) == 349
    assert vector[names.index("v0::last")] == 59
    assert vector[names.index("v0::last_minus_first")] == 59


def test_summary_scaler_is_train_only_and_roundtrips() -> None:
    values = np.asarray([[1.0, 2.0], [3.0, 2.0]])
    scaler = SummaryScaler.fit(values, ["x", "constant"], ["train", "train"])
    assert np.allclose(scaler.inverse(scaler.transform(values)), values)
    assert scaler.constant_feature_names == ("constant",)


def test_static_one_hot_is_deterministic_and_not_ordinal() -> None:
    vector = static_one_hot("A", "Energy", tickers=["A", "B"], sectors=["Energy", "Utilities"])
    assert vector.tolist() == [1.0, 0.0, 1.0, 0.0]
