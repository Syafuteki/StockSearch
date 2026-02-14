import datetime as dt
import logging

import pandas as pd
from sqlalchemy import and_, desc, func, select
from sqlalchemy.dialects.postgresql import insert

from libs.models import Alert, FeatureSnapshot, RuleVersion, Signal, SymbolMaster
from libs.rules import get_active_rule

logger = logging.getLogger(__name__)


def run(session):
    rv, rule = get_active_rule(session)
    latest_date = session.execute(select(func.max(FeatureSnapshot.trade_date))).scalar_one_or_none()
    if latest_date is None:
        logger.warning("No features to screen")
        return []

    rows = session.execute(
        select(FeatureSnapshot, SymbolMaster)
        .join(SymbolMaster, SymbolMaster.code == FeatureSnapshot.code)
        .where(FeatureSnapshot.trade_date == latest_date)
    ).all()
    if not rows:
        return []

    data = []
    for f, sm in rows:
        data.append(
            {
                "code": f.code,
                "trade_date": f.trade_date,
                "close": f.close,
                "ret_1d": f.ret_1d,
                "ret_5d": f.ret_5d,
                "ma20": f.ma20,
                "ma60": f.ma60,
                "highest_high_20d": f.highest_high_20d,
                "vol_ratio_20": f.vol_ratio_20,
                "adv20_traded_value": f.adv20_traded_value,
                "adv20_volume": f.adv20_volume,
                "scale_category": sm.scale_category,
            }
        )
    df = pd.DataFrame(data)
    if df.empty:
        return []

    scale_filter_available = df["scale_category"].notna().any()
    if not scale_filter_available:
        logger.warning("scale_category unavailable; fallback flag active and filter cannot be applied")

    cond = (
        (df["close"] >= rule.price_min_jpy)
        & (df["adv20_traded_value"] >= rule.adv20_traded_value_min_jpy)
        & (df["adv20_volume"] >= rule.adv20_volume_min)
        & (df["close"] > df["highest_high_20d"])
        & (df["vol_ratio_20"] >= rule.vol_ratio_20_min)
        & (df["close"] > df["ma20"])
        & (df["ma20"] > df["ma60"])
        & (df["ret_1d"] < rule.ret_1d_max)
    )
    if scale_filter_available and rule.scale_category_allow:
        cond = cond & (df["scale_category"].isin(rule.scale_category_allow))

    screened = df[cond].copy()
    if screened.empty:
        logger.info("No screened candidates")
        return []

    w = rule.score_weights
    screened["score"] = (
        w["ret_5"] * screened["ret_5d"]
        + w["vol_ratio_20"] * screened["vol_ratio_20"]
        + w["close_ma20_ratio"] * ((screened["close"] / screened["ma20"]) - 1)
    )
    screened = screened.sort_values("score", ascending=False).head(rule.store_top_n).reset_index(drop=True)
    screened["rank"] = screened.index + 1

    to_insert = []
    for _, row in screened.iterrows():
        to_insert.append(
            {
                "code": row["code"],
                "trade_date": latest_date,
                "rule_version_id": rv.id,
                "score": float(row["score"]),
                "rank": int(row["rank"]),
                "payload": {k: (None if pd.isna(v) else (float(v) if isinstance(v, (float, int)) else v)) for k, v in row.to_dict().items()},
            }
        )

    stmt = insert(Signal).values(to_insert)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Signal.code, Signal.trade_date, Signal.rule_version_id],
        set_={"score": stmt.excluded.score, "rank": stmt.excluded.rank, "payload": stmt.excluded.payload},
    )
    session.execute(stmt)
    session.flush()

    cutoff = latest_date - dt.timedelta(days=rule.cooldown_days)
    signals = session.execute(
        select(Signal)
        .where(and_(Signal.trade_date == latest_date, Signal.rule_version_id == rv.id))
        .order_by(desc(Signal.score))
    ).scalars().all()

    notify = []
    for s in signals:
        last_alerted = session.execute(
            select(func.max(Signal.trade_date))
            .select_from(Alert)
            .join(Signal, Signal.id == Alert.signal_id)
            .where(Signal.code == s.code)
        ).scalar_one_or_none()
        if not last_alerted or last_alerted <= cutoff:
            notify.append(s)
            continue
        prev_score = session.execute(
            select(Signal.score)
            .where(Signal.code == s.code, Signal.trade_date == last_alerted)
            .order_by(Signal.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if prev_score and (s.score - prev_score) / abs(prev_score) >= rule.override_if_score_improves_pct:
            notify.append(s)

    return notify[: rule.notify_top_n]
