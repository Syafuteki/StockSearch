import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from libs.models import DailyBar, Signal, SignalOutcome

logger = logging.getLogger(__name__)


def run(session):
    signals = session.execute(
        select(Signal).outerjoin(SignalOutcome, SignalOutcome.signal_id == Signal.id).where(SignalOutcome.id.is_(None))
    ).scalars().all()
    if not signals:
        return

    payload = []
    for s in signals:
        bars = session.execute(
            select(DailyBar)
            .where(DailyBar.code == s.code, DailyBar.trade_date > s.trade_date)
            .order_by(DailyBar.trade_date.asc())
            .limit(6)
        ).scalars().all()
        if len(bars) < 2:
            continue
        entry = bars[0].open
        closes = [b.close for b in bars[1:6]]
        lows = [b.low for b in bars[1:6]]

        def _ret(n: int):
            if len(closes) < n:
                return None
            return closes[n - 1] / entry - 1

        max_dd = None
        if lows:
            max_dd = min((l / entry - 1) for l in lows)

        payload.append(
            {
                "signal_id": s.id,
                "ret_next_1d": _ret(1),
                "ret_next_3d": _ret(3),
                "ret_next_5d": _ret(5),
                "max_dd_5d": max_dd,
            }
        )

    if payload:
        stmt = insert(SignalOutcome).values(payload)
        stmt = stmt.on_conflict_do_update(
            index_elements=[SignalOutcome.signal_id],
            set_={
                "ret_next_1d": stmt.excluded.ret_next_1d,
                "ret_next_3d": stmt.excluded.ret_next_3d,
                "ret_next_5d": stmt.excluded.ret_next_5d,
                "max_dd_5d": stmt.excluded.max_dd_5d,
            },
        )
        session.execute(stmt)
    logger.info("Evaluator completed")
