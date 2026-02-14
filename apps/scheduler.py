import datetime as dt
import logging

from apps.collector.main import run as run_collector
from apps.evaluator.main import run as run_evaluator
from apps.features.main import run as run_features
from apps.llm_agent.main import generate_explanations, propose_rule_improvements
from apps.notifier.main import run as run_notifier
from apps.screener.main import run as run_screener
from libs.db import session_scope
from libs.rules import ensure_rule_version, get_active_rule

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


def is_business_day(d: dt.date) -> bool:
    return d.weekday() < 5


def main():
    now = dt.datetime.now()
    if not is_business_day(now.date()):
        logger.info("Weekend skip")
        return
    if now.hour < 15 or (now.hour == 15 and now.minute < 30):
        logger.info("Before close (15:30) skip")
        return

    with session_scope() as session:
        ensure_rule_version(session, "config/rules_v1.yaml")
        run_collector(session)
        run_features(session)
        candidates = run_screener(session)
        explanations = generate_explanations(candidates)
        run_notifier(session, candidates, explanations)
        run_evaluator(session)
        rv, _ = get_active_rule(session)
        propose_rule_improvements(session, rv)
        logger.info("Pipeline completed and notifications sent immediately after processing")


if __name__ == "__main__":
    main()
