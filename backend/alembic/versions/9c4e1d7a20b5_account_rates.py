"""account rates

Revision ID: 9c4e1d7a20b5
Revises: 31b92aca5d01
Create Date: 2026-12-22 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "9c4e1d7a20b5"
down_revision = "31b92aca5d01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_rates",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("since", sa.Date(), nullable=False),
        sa.Column("rate", sa.Double(), nullable=False),
        sa.Column("tax_rate", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("account_id", "since"),
    )
    # Older rates were not stored, so the current one applies to the whole past.
    op.execute(
        "INSERT INTO account_rates (account_id, since, rate, tax_rate) "
        "SELECT id, opened_on, rate, tax_rate FROM accounts"
    )


def downgrade() -> None:
    op.drop_table("account_rates")
