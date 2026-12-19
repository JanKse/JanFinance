"""variable income

Revision ID: 2f981059c677
Revises: b2457b184824
Create Date: 2026-12-19 16:57:39.118455
"""

import sqlalchemy as sa
from alembic import op

revision = "2f981059c677"
down_revision = "b2457b184824"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("plan", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "income_method",
                sa.Enum("priemer", "median", name="incomemethod"),
                nullable=False,
                server_default="priemer",
            )
        )
        batch_op.add_column(
            sa.Column("income_months", sa.Integer(), nullable=False, server_default="6")
        )
        batch_op.add_column(sa.Column("minimum_income", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("plan", schema=None) as batch_op:
        batch_op.drop_column("minimum_income")
        batch_op.drop_column("income_months")
        batch_op.drop_column("income_method")
