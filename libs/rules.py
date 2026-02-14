import hashlib
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select, update

from libs.models import RuleVersion


class RuleConfig(BaseModel):
    name: str = "swing_breakout"
    version: int = 1
    price_min_jpy: float
    scale_category_allow: list[str] = Field(default_factory=list)
    adv20_traded_value_min_jpy: float
    adv20_volume_min: float
    vol_ratio_20_min: float
    ret_1d_max: float
    score_weights: dict[str, float]
    store_top_n: int
    notify_top_n: int
    cooldown_days: int
    override_if_score_improves_pct: float
    entry: str
    stop_pct: float
    target_pct: float
    time_stop_days: int


def load_rule_yaml(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate_rule_dict(data: dict[str, Any]) -> RuleConfig:
    return RuleConfig.model_validate(data)


def checksum_yaml(yaml_content: str) -> str:
    return hashlib.sha256(yaml_content.encode("utf-8")).hexdigest()


def ensure_rule_version(session, yaml_path: str | Path) -> RuleVersion:
    content = Path(yaml_path).read_text(encoding="utf-8")
    data = yaml.safe_load(content)
    validate_rule_dict(data)
    digest = checksum_yaml(content)

    existing = session.execute(
        select(RuleVersion).where(RuleVersion.checksum == digest)
    ).scalar_one_or_none()
    if existing:
        if not existing.is_active:
            session.execute(update(RuleVersion).values(is_active=False))
            existing.is_active = True
        return existing

    session.execute(update(RuleVersion).values(is_active=False))
    rv = RuleVersion(
        name=data["name"],
        version=data["version"],
        yaml_content=content,
        checksum=digest,
        is_active=True,
        status="active",
    )
    session.add(rv)
    session.flush()
    return rv


def get_active_rule(session) -> tuple[RuleVersion, RuleConfig]:
    rv = session.execute(
        select(RuleVersion).where(RuleVersion.is_active.is_(True)).order_by(RuleVersion.id.desc())
    ).scalar_one()
    try:
        rule = validate_rule_dict(yaml.safe_load(rv.yaml_content))
    except ValidationError as exc:
        raise ValueError(f"Active rule validation failed: {exc}") from exc
    return rv, rule
