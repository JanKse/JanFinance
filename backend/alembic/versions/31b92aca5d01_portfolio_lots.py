"""portfolio lots

Revision ID: 31b92aca5d01
Revises: 3bb207a6d267
Create Date: 2026-12-19 21:23:26.412596
"""

import sqlalchemy as sa
from alembic import op

revision = "31b92aca5d01"
down_revision = "3bb207a6d267"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "portfolio_lots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("opened_on", sa.Date(), nullable=True),
        sa.Column("quantity", sa.Double(), nullable=False),
        sa.Column("open_price", sa.Double(), nullable=True),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=True),
        sa.Column("unrealized_pnl", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["position_id"], ["portfolio_positions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("portfolio_lots", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_portfolio_lots_position_id"), ["position_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("portfolio_lots", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_portfolio_lots_position_id"))

    op.drop_table("portfolio_lots")
