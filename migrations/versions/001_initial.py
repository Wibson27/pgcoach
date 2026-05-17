"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-05-17

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "monitored_databases",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(128), unique=True, nullable=False),
        sa.Column("dsn", sa.Text, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
    )

    op.create_table(
        "query_observations",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("database_id", sa.Integer, sa.ForeignKey("monitored_databases.id"), nullable=False),
        sa.Column("queryid", sa.BigInteger, nullable=False, index=True),
        sa.Column("query_text", sa.Text, nullable=False),
        sa.Column("calls", sa.BigInteger, nullable=False),
        sa.Column("total_exec_ms", sa.Float, nullable=False),
        sa.Column("mean_exec_ms", sa.Float, nullable=False),
        sa.Column("rows", sa.BigInteger, nullable=False),
        sa.Column(
            "observed_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
    )
    op.create_index(
        "ix_query_observations_db_queryid_time",
        "query_observations",
        ["database_id", "queryid", "observed_at"],
    )

    op.create_table(
        "plan_snapshots",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("database_id", sa.Integer, sa.ForeignKey("monitored_databases.id"), nullable=False),
        sa.Column("queryid", sa.BigInteger, nullable=False, index=True),
        sa.Column("plan", JSONB, nullable=False),
        sa.Column("total_cost", sa.Float, nullable=False),
        sa.Column("has_seq_scan", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column(
            "captured_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
    )
    op.create_index(
        "ix_plan_snapshots_db_queryid_time",
        "plan_snapshots",
        ["database_id", "queryid", "captured_at"],
    )

    op.create_table(
        "regressions",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("database_id", sa.Integer, sa.ForeignKey("monitored_databases.id"), nullable=False),
        sa.Column("queryid", sa.BigInteger, nullable=False, index=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("baseline_plan_id", sa.BigInteger, sa.ForeignKey("plan_snapshots.id"), nullable=False),
        sa.Column("current_plan_id", sa.BigInteger, sa.ForeignKey("plan_snapshots.id"), nullable=False),
        sa.Column("severity", sa.Float, nullable=False),
        sa.Column(
            "detected_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "recommendations",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("database_id", sa.Integer, sa.ForeignKey("monitored_databases.id"), nullable=False),
        sa.Column("queryid", sa.BigInteger, nullable=False, index=True),
        sa.Column("plan_id", sa.BigInteger, sa.ForeignKey("plan_snapshots.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("proposal", JSONB, nullable=False),
        sa.Column("hypothetical_plan", JSONB, nullable=True),
        sa.Column("projected_improvement_pct", sa.Float, nullable=True),
        sa.Column("writeup_md", sa.Text, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_recommendations_status_created",
        "recommendations",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_recommendations_status_created", table_name="recommendations")
    op.drop_table("recommendations")
    op.drop_table("regressions")
    op.drop_index("ix_plan_snapshots_db_queryid_time", table_name="plan_snapshots")
    op.drop_table("plan_snapshots")
    op.drop_index("ix_query_observations_db_queryid_time", table_name="query_observations")
    op.drop_table("query_observations")
    op.drop_table("monitored_databases")
