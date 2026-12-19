"""portfolio deposits

Revision ID: 3bb207a6d267
Revises: 7f5b3d16965e
Create Date: 2026-12-19 20:59:12.086796
"""

import sqlalchemy as sa
from alembic import op

revision = "3bb207a6d267"
down_revision = "7f5b3d16965e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "portfolio_deposits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("amount_base", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("portfolio_deposits", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_portfolio_deposits_date"), ["date"], unique=False)

    with op.batch_alter_table("portfolio_sync", schema=None) as batch_op:
        batch_op.add_column(sa.Column("deposits_since", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("portfolio_sync", schema=None) as batch_op:
        batch_op.drop_column("deposits_since")

    with op.batch_alter_table("portfolio_deposits", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_portfolio_deposits_date"))

    op.drop_table("portfolio_deposits")
