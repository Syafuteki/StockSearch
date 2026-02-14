import json
import logging

from sqlalchemy import func, select

from libs.lmstudio_client import LMStudioClient
from libs.models import LLMProposal, RuleVersion, Signal, SignalOutcome

logger = logging.getLogger(__name__)


def generate_explanations(signals: list[Signal]) -> dict[int, str]:
    if not signals:
        return {}
    client = LMStudioClient()
    payload = [
        {
            "signal_id": s.id,
            "code": s.code,
            "score": s.score,
            "rank": s.rank,
            "metrics": s.payload,
        }
        for s in signals
    ]
    prompt = (
        "入力JSONの値だけを使い、捏造せずに各銘柄を2文で説明してください。"
        "出力はJSON objectで key=signal_id value=説明文。"
    )
    text = client.chat(
        [
            {"role": "system", "content": "あなたは厳密な日本株スクリーナー説明生成器です。"},
            {"role": "user", "content": prompt + "\n" + json.dumps(payload, ensure_ascii=False)},
        ]
    )
    try:
        parsed = json.loads(text)
        return {int(k): str(v) for k, v in parsed.items()}
    except Exception:
        logger.exception("Failed to parse explanation JSON")
        return {}


def propose_rule_improvements(session, rule_version: RuleVersion):
    outcomes = session.execute(
        select(SignalOutcome.ret_next_1d, SignalOutcome.ret_next_3d, SignalOutcome.ret_next_5d, SignalOutcome.max_dd_5d)
        .join(Signal, Signal.id == SignalOutcome.signal_id)
        .where(Signal.rule_version_id == rule_version.id)
    ).all()
    if not outcomes:
        return

    avg = {
        "ret_next_1d": float(sum(o[0] or 0 for o in outcomes) / len(outcomes)),
        "ret_next_3d": float(sum(o[1] or 0 for o in outcomes) / len(outcomes)),
        "ret_next_5d": float(sum(o[2] or 0 for o in outcomes) / len(outcomes)),
        "max_dd_5d": float(sum(o[3] or 0 for o in outcomes) / len(outcomes)),
    }
    client = LMStudioClient()
    prompt = (
        "次の現行YAMLと評価要約に基づき、改善案を2つ(conservative/aggressive)作成。"
        "自動適用はしない。出力はJSON {conservative: <yaml>, aggressive: <yaml>}"
    )
    text = client.chat(
        [
            {"role": "system", "content": "あなたはルール改善提案エージェント。提案のみ行い、適用はしない。"},
            {"role": "user", "content": prompt + "\ncurrent:\n" + rule_version.yaml_content + "\nmetrics:" + json.dumps(avg)},
        ]
    )
    try:
        data = json.loads(text)
    except Exception:
        logger.exception("Failed parse proposal JSON")
        return

    for mode in ["conservative", "aggressive"]:
        y = data.get(mode)
        if y:
            session.add(LLMProposal(rule_version_id=rule_version.id, mode=mode, proposal_yaml=str(y), status="proposed"))
