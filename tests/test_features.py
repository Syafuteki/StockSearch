import pandas as pd

from apps.features.main import compute_features


def test_compute_features_required_columns():
    dates = pd.date_range("2024-01-01", periods=70, freq="D")
    df = pd.DataFrame(
        {
            "trade_date": dates,
            "open": [100 + i for i in range(70)],
            "high": [101 + i for i in range(70)],
            "low": [99 + i for i in range(70)],
            "close": [100 + i for i in range(70)],
            "volume": [1000 + i * 10 for i in range(70)],
        }
    )
    out = compute_features(df)
    assert {"ret_1d", "ret_5d", "ma20", "ma60", "highest_high_20d", "vol_ma20", "vol_ratio_20", "traded_value", "adv20_traded_value", "gap_pct"}.issubset(set(out.columns))
    last = out.iloc[-1]
    assert last["ma20"] is not None
    assert last["ma60"] is not None
