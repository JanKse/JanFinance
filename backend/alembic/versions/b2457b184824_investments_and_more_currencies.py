"""investments and more currencies

Revision ID: b2457b184824
Revises: f349f4fffbee
Create Date: 2026-12-19 16:50:37.496244
"""

import sqlalchemy as sa
from alembic import op

revision = "b2457b184824"
down_revision = "f349f4fffbee"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "portfolio_positions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("isin", sa.String(), nullable=True),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("quantity", sa.Double(), nullable=False),
        sa.Column("price", sa.Double(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=True),
        sa.Column("unrealized_pnl", sa.Integer(), nullable=True),
        sa.Column("fx_rate_to_base", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "portfolio_sync",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("attempted_at", sa.DateTime(), nullable=True),
        sa.Column("succeeded_at", sa.DateTime(), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "portfolio_values",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("cash", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("date"),
    )
    # Recreated because the primary key changes. Stored rates are kept.
    op.create_table(
        "exchange_rates_new",
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("fetched_on", sa.Date(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("per_eur", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("currency", "fetched_on"),
    )
    op.execute(
        "INSERT INTO exchange_rates_new (currency, fetched_on, date, per_eur) "
        "SELECT 'CZK', fetched_on, date, czk_per_eur FROM exchange_rates"
    )
    op.drop_table("exchange_rates")
    op.rename_table("exchange_rates_new", "exchange_rates")


def downgrade() -> None:
    op.create_table(
        "exchange_rates_old",
        sa.Column("fetched_on", sa.Date(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("czk_per_eur", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("fetched_on"),
    )
    op.execute(
        "INSERT INTO exchange_rates_old (fetched_on, date, czk_per_eur) "
        "SELECT fetched_on, date, per_eur FROM exchange_rates WHERE currency = 'CZK'"
    )
    op.drop_table("exchange_rates")
    op.rename_table("exchange_rates_old", "exchange_rates")
    op.drop_table("portfolio_values")
    op.drop_table("portfolio_sync")
    op.drop_table("portfolio_positions")
