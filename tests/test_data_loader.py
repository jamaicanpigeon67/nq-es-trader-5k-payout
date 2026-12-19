from __future__ import annotations

import pandas as pd

from data.loader import load_csv


def test_load_csv_preserves_reported_zero_volume(tmp_path):
    source = tmp_path / 'bars.csv'
    pd.DataFrame({
        'datetime': ['2026-01-02 09:30:00', '2026-01-02 09:31:00'],
        'open': [100.0, 100.25],
        'high': [100.25, 100.50],
        'low': [99.75, 100.0],
        'close': [100.0, 100.25],
        'volume': [0, 10],
    }).to_csv(source, index=False)

    bars = load_csv(str(source))

    assert bars['volume'].tolist() == [0, 10]
