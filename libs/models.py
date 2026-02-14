from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class SymbolMaster(Base):
    __tablename__ = "symbol_master"

    code = Column(String(10), primary_key=True)
    company_name = Column(String(255), nullable=True)
    market_code = Column(String(50), nullable=True)
    market_name = Column(String(255), nullable=True)
    scale_category = Column(String(255), nullable=True)
    active = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class DailyBar(Base):
    __tablename__ = "daily_bars"
    __table_args__ = (UniqueConstraint("code", "trade_date", name="uq_daily_bars_code_date"),)

    id = Column(Integer, primary_key=True)
    code = Column(String(10), ForeignKey("symbol_master.code"), nullable=False)
    trade_date = Column(Date, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    turnover_value = Column(Float, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class FeatureSnapshot(Base):
    __tablename__ = "feature_snapshots"
    __table_args__ = (UniqueConstraint("code", "trade_date", name="uq_features_code_date"),)

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False)
    trade_date = Column(Date, nullable=False)
    close = Column(Float)
    ret_1d = Column(Float)
    ret_5d = Column(Float)
    ma20 = Column(Float)
    ma60 = Column(Float)
    highest_high_20d = Column(Float)
    vol_ma20 = Column(Float)
    vol_ratio_20 = Column(Float)
    traded_value = Column(Float)
    adv20_traded_value = Column(Float)
    adv20_volume = Column(Float)
    gap_pct = Column(Float)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class RuleVersion(Base):
    __tablename__ = "rule_versions"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    version = Column(Integer, nullable=False)
    yaml_content = Column(Text, nullable=False)
    checksum = Column(String(64), nullable=False)
    is_active = Column(Boolean, default=False, nullable=False)
    status = Column(String(32), default="active", nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class Signal(Base):
    __tablename__ = "signals"
    __table_args__ = (UniqueConstraint("code", "trade_date", "rule_version_id", name="uq_signals_code_date_rule"),)

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False)
    trade_date = Column(Date, nullable=False)
    rule_version_id = Column(Integer, ForeignKey("rule_versions.id"), nullable=False)
    score = Column(Float, nullable=False)
    rank = Column(Integer, nullable=False)
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("signal_id", name="uq_alerts_signal_id"),)

    id = Column(Integer, primary_key=True)
    signal_id = Column(Integer, ForeignKey("signals.id"), nullable=False)
    sent_at = Column(DateTime, server_default=func.now())
    webhook_url = Column(Text, nullable=True)
    response_status = Column(Integer, nullable=True)
    response_body = Column(Text, nullable=True)


class SignalOutcome(Base):
    __tablename__ = "signal_outcomes"
    __table_args__ = (UniqueConstraint("signal_id", name="uq_signal_outcomes_signal_id"),)

    id = Column(Integer, primary_key=True)
    signal_id = Column(Integer, ForeignKey("signals.id"), nullable=False)
    ret_next_1d = Column(Float)
    ret_next_3d = Column(Float)
    ret_next_5d = Column(Float)
    max_dd_5d = Column(Float)
    evaluated_at = Column(DateTime, server_default=func.now())


class LLMProposal(Base):
    __tablename__ = "llm_proposals"

    id = Column(Integer, primary_key=True)
    rule_version_id = Column(Integer, ForeignKey("rule_versions.id"), nullable=False)
    mode = Column(String(32), nullable=False)  # conservative/aggressive
    proposal_yaml = Column(Text, nullable=False)
    status = Column(String(32), default="proposed", nullable=False)
    created_at = Column(DateTime, server_default=func.now())
