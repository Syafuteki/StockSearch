import logging

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from libs.models import DailyBar, FeatureSnapshot

logger = logging.getLogger(__name__)


def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.sort_values("trade_date").copy()
    d["prev_close"] = d["close"].shift(1)
    d["ret_1d"] = d["close"].pct_change(1)
    d["ret_5d"] = d["close"].pct_change(5)
    d["ma20"] = d["close"].rolling(20).mean()
    d["ma60"] = d["close"].rolling(60).mean()
    d["highest_high_20d"] = d["high"].rolling(20).max().shift(1)
    d["vol_ma20"] = d["volume"].rolling(20).mean()
    d["vol_ratio_20"] = d["volume"] / d["vol_ma20"]
    d["traded_value"] = d["close"] * d["volume"]
    d["adv20_traded_value"] = d["traded_value"].rolling(20).mean()
    d["adv20_volume"] = d["volume"].rolling(20).mean()
    d["gap_pct"] = (d["open"] - d["prev_close"]) / d["prev_close"]
    return d


def run(session):
    rows = session.execute(select(DailyBar)).scalars().all()
    if not rows:
        logger.warning("No daily bars for feature calculation")
        return
    frame = pd.DataFrame([
        {
            "code": r.code,
            "trade_date": r.trade_date,
            "open": r.open,
            "high": r.high,
            "low": r.low,
            "close": r.close,
            "volume": r.volume,
        }
        for r in rows
    ])
    all_payload = []
    for code, g in frame.groupby("code"):
        f = compute_features(g)
        for _, r in f.iterrows():
            all_payload.append(
                {
                    "code": code,
                    "trade_date": r["trade_date"],
                    "close": None if pd.isna(r["close"]) else float(r["close"]),
                    "ret_1d": None if pd.isna(r["ret_1d"]) else float(r["ret_1d"]),
                    "ret_5d": None if pd.isna(r["ret_5d"]) else float(r["ret_5d"]),
                    "ma20": None if pd.isna(r["ma20"]) else float(r["ma20"]),
                    "ma60": None if pd.isna(r["ma60"]) else float(r["ma60"]),
                    "highest_high_20d": None if pd.isna(r["highest_high_20d"]) else float(r["highest_high_20d"]),
                    "vol_ma20": None if pd.isna(r["vol_ma20"]) else float(r["vol_ma20"]),
                    "vol_ratio_20": None if pd.isna(r["vol_ratio_20"]) else float(r["vol_ratio_20"]),
                    "traded_value": None if pd.isna(r["traded_value"]) else float(r["traded_value"]),
                    "adv20_traded_value": None if pd.isna(r["adv20_traded_value"]) else float(r["adv20_traded_value"]),
                    "adv20_volume": None if pd.isna(r["adv20_volume"]) else float(r["adv20_volume"]),
                    "gap_pct": None if pd.isna(r["gap_pct"]) else float(r["gap_pct"]),
                }
            )

    if not all_payload:
        return

    stmt = insert(FeatureSnapshot).values(all_payload)
    stmt = stmt.on_conflict_do_update(
        index_elements=[FeatureSnapshot.code, FeatureSnapshot.trade_date],
        set_={
            "close": stmt.excluded.close,
            "ret_1d": stmt.excluded.ret_1d,
            "ret_5d": stmt.excluded.ret_5d,
            "ma20": stmt.excluded.ma20,
            "ma60": stmt.excluded.ma60,
            "highest_high_20d": stmt.excluded.highest_high_20d,
            "vol_ma20": stmt.excluded.vol_ma20,
            "vol_ratio_20": stmt.excluded.vol_ratio_20,
            "traded_value": stmt.excluded.traded_value,
            "adv20_traded_value": stmt.excluded.adv20_traded_value,
            "adv20_volume": stmt.excluded.adv20_volume,
            "gap_pct": stmt.excluded.gap_pct,
        },
    )
    session.execute(stmt)
    logger.info("Features completed")
