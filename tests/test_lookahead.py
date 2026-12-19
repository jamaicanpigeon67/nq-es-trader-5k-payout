from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from strategy.quant.features import compute_all_quant_features
from strategy.vwap import compute_opening_range, compute_vwap


def _bars(count: int = 240) -> pd.DataFrame:
    index = np.arange(count, dtype=float)
    close = 20000 + np.sin(index / 3) * 4 + index * 0.01
    open_price = close + np.cos(index / 2) * 0.5
    return pd.DataFrame({
        'datetime': pd.date_range('2025-05-09 09:30', periods=count, freq='min'),
        'open': open_price,
        'high': np.maximum(open_price, close) + 0.75,
        'low': np.minimum(open_price, close) - 0.75,
        'close': close,
        'volume': 100 + (index.astype(int) % 17),
    })


def _features(bars: pd.DataFrame) -> pd.DataFrame:
    result = compute_vwap(bars)
    result = compute_opening_range(result)
    return compute_all_quant_features(result)


def test_shared_features_are_prefix_invariant():
    bars = _bars()
    full = _features(bars)
    feature_columns = [
        column for column in full.columns
        if column not in {'open', 'high', 'low', 'close', 'volume'}
    ]

    for end in (5, 14, 15, 16, 45, 120, len(bars)):
        prefix = _features(bars.iloc[:end].copy())
        assert_frame_equal(
            full.iloc[:end][feature_columns].reset_index(drop=True),
            prefix[feature_columns].reset_index(drop=True),
            check_exact=False,
            rtol=1e-12,
            atol=1e-12,
        )
