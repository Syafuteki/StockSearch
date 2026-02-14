import datetime as dt
import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from libs.jquants_client import JQuantsClient
from libs.models import DailyBar, SymbolMaster

logger = logging.getLogger(__name__)


def _to_date(v: str) -> dt.date:
    return dt.datetime.strptime(v[:10], "%Y-%m-%d").date()


def run(session, lookback_days: int = 120):
    client = JQuantsClient()
    masters = client.fetch_listed_info()
    if not masters:
        logger.warning("No master data from J-Quants")
        return

    stmt = insert(SymbolMaster).values([
        {
            "code": str(m.get("Code") or m.get("code") or "").strip(),
            "company_name": m.get("CompanyName") or m.get("company_name"),
            "market_code": m.get("MarketCode") or m.get("market_code"),
            "market_name": m.get("MarketCodeName") or m.get("market_name"),
            "scale_category": m.get("ScaleCategory") or m.get("scale_category"),
            "active": True,
        }
        for m in masters
        if (m.get("Code") or m.get("code"))
    ])
    stmt = stmt.on_conflict_do_update(
        index_elements=[SymbolMaster.code],
        set_={
            "company_name": stmt.excluded.company_name,
            "market_code": stmt.excluded.market_code,
            "market_name": stmt.excluded.market_name,
            "scale_category": stmt.excluded.scale_category,
            "active": True,
        },
    )
    session.execute(stmt)
    session.flush()

    codes = session.execute(select(SymbolMaster.code).where(SymbolMaster.active.is_(True))).scalars().all()
    to_date = dt.date.today()
    from_date = to_date - dt.timedelta(days=lookback_days)
    for code in codes:
        try:
            quotes = client.fetch_daily_quotes(code, from_date=from_date, to_date=to_date)
        except Exception:
            logger.exception("Failed daily quotes code=%s", code)
            continue
        rows = []
        for q in quotes:
            date_raw = q.get("Date") or q.get("date")
            open_ = q.get("Open") or q.get("open")
            high = q.get("High") or q.get("high")
            low = q.get("Low") or q.get("low")
            close = q.get("Close") or q.get("close")
            vol = q.get("Volume") or q.get("volume")
            if not (date_raw and open_ and high and low and close):
                continue
            rows.append(
                {
                    "code": code,
                    "trade_date": _to_date(date_raw),
                    "open": float(open_),
                    "high": float(high),
                    "low": float(low),
                    "close": float(close),
                    "volume": float(vol or 0),
                    "turnover_value": float(q.get("TurnoverValue") or q.get("turnover_value") or 0),
                }
            )
        if not rows:
            continue
        d_stmt = insert(DailyBar).values(rows)
        d_stmt = d_stmt.on_conflict_do_update(
            index_elements=[DailyBar.code, DailyBar.trade_date],
            set_={
                "open": d_stmt.excluded.open,
                "high": d_stmt.excluded.high,
                "low": d_stmt.excluded.low,
                "close": d_stmt.excluded.close,
                "volume": d_stmt.excluded.volume,
                "turnover_value": d_stmt.excluded.turnover_value,
            },
        )
        session.execute(d_stmt)
    logger.info("Collector completed")
