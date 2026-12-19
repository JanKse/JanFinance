"""recurring income

Revision ID: 7f5b3d16965e
Revises: 2f981059c677
Create Date: 2026-12-19 20:51:46.157556
"""

import sqlalchemy as sa
from alembic import op

revision = "7f5b3d16965e"
down_revision = "2f981059c677"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("subscriptions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "type",
                sa.Enum("vydavok", "prijem", name="subscriptiontype"),
                nullable=False,
                server_default="vydavok",
            )
        )


def downgrade() -> None:
    # Not in batch mode, recreating the table would delete the linked payments.
    op.drop_column("subscriptions", "type")
