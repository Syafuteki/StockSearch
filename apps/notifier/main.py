import logging
import os

import requests
from sqlalchemy import select

from libs.models import Alert, RuleVersion, Signal

logger = logging.getLogger(__name__)


def run(session, signals: list[Signal], explanations: dict[int, str]):
    webhook = os.getenv("DISCORD_WEBHOOK_URL")
    if not webhook:
        logger.warning("DISCORD_WEBHOOK_URL is not set")
        return

    rv = session.execute(select(RuleVersion).where(RuleVersion.is_active.is_(True))).scalar_one()
    for s in signals:
        exists = session.execute(select(Alert).where(Alert.signal_id == s.id)).scalar_one_or_none()
        if exists:
            continue
        msg = (
            f"**{s.rank}. {s.code}** score={s.score:.4f}\n"
            f"entry=next_open / stop=7% / target=15% / time_stop=10営業日\n"
            f"rule={rv.name} v{rv.version}\n"
            f"{explanations.get(s.id, '')}"
        )
        status = None
        body = None
        try:
            resp = requests.post(webhook, json={"content": msg}, timeout=30)
            status = resp.status_code
            body = resp.text[:1000]
            resp.raise_for_status()
        except Exception:
            logger.exception("Discord notification failed signal_id=%s", s.id)
        finally:
            session.add(Alert(signal_id=s.id, webhook_url=webhook, response_status=status, response_body=body))
