"""add user account status

Revision ID: 7692a7f0bdc9
Revises: 0ebec1d17a64
Create Date: 2026-12-19 09:54:45.215194

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7692a7f0bdc9'
down_revision: Union[str, Sequence[str], None] = '0ebec1d17a64'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "is_active")
    # ### end Alembic commands ###
