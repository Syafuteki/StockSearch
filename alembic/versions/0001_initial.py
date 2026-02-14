"""initial schema"""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "symbol_master",
        sa.Column("code", sa.String(length=10), primary_key=True),
        sa.Column("company_name", sa.String(length=255)),
        sa.Column("market_code", sa.String(length=50)),
        sa.Column("market_name", sa.String(length=255)),
        sa.Column("scale_category", sa.String(length=255)),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_at", sa.DateTime()),
    )
    op.create_table(
        "daily_bars",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=10), sa.ForeignKey("symbol_master.code"), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.Column("turnover_value", sa.Float()),
        sa.UniqueConstraint("code", "trade_date", name="uq_daily_bars_code_date"),
    )
    op.create_table(
        "feature_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("close", sa.Float()),
        sa.Column("ret_1d", sa.Float()),
        sa.Column("ret_5d", sa.Float()),
        sa.Column("ma20", sa.Float()),
        sa.Column("ma60", sa.Float()),
        sa.Column("highest_high_20d", sa.Float()),
        sa.Column("vol_ma20", sa.Float()),
        sa.Column("vol_ratio_20", sa.Float()),
        sa.Column("traded_value", sa.Float()),
        sa.Column("adv20_traded_value", sa.Float()),
        sa.Column("adv20_volume", sa.Float()),
        sa.Column("gap_pct", sa.Float()),
        sa.UniqueConstraint("code", "trade_date", name="uq_features_code_date"),
    )
    op.create_table(
        "rule_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("yaml_content", sa.Text(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(length=32), nullable=False),
    )
    op.create_table(
        "signals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("rule_version_id", sa.Integer(), sa.ForeignKey("rule_versions.id"), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.UniqueConstraint("code", "trade_date", "rule_version_id", name="uq_signals_code_date_rule"),
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("signal_id", sa.Integer(), sa.ForeignKey("signals.id"), nullable=False),
        sa.Column("sent_at", sa.DateTime()),
        sa.Column("webhook_url", sa.Text()),
        sa.Column("response_status", sa.Integer()),
        sa.Column("response_body", sa.Text()),
        sa.UniqueConstraint("signal_id", name="uq_alerts_signal_id"),
    )
    op.create_table(
        "signal_outcomes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("signal_id", sa.Integer(), sa.ForeignKey("signals.id"), nullable=False),
        sa.Column("ret_next_1d", sa.Float()),
        sa.Column("ret_next_3d", sa.Float()),
        sa.Column("ret_next_5d", sa.Float()),
        sa.Column("max_dd_5d", sa.Float()),
        sa.UniqueConstraint("signal_id", name="uq_signal_outcomes_signal_id"),
    )
    op.create_table(
        "llm_proposals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("rule_version_id", sa.Integer(), sa.ForeignKey("rule_versions.id"), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("proposal_yaml", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("llm_proposals")
    op.drop_table("signal_outcomes")
    op.drop_table("alerts")
    op.drop_table("signals")
    op.drop_table("rule_versions")
    op.drop_table("feature_snapshots")
    op.drop_table("daily_bars")
    op.drop_table("symbol_master")
