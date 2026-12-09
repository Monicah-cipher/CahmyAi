"""make timestamp defaults portable to SQLite

Revision ID: c82e6d1d2b14
Revises: c4ec700b9372
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c82e6d1d2b14"
down_revision: Union[str, Sequence[str], None] = "c4ec700b9372"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ("users", "projects"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "created_at",
                existing_type=sa.DateTime(timezone=True),
                existing_nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            )
            batch.alter_column(
                "updated_at",
                existing_type=sa.DateTime(timezone=True),
                existing_nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            )


def downgrade() -> None:
    for table in ("users", "projects"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), server_default=None)
            batch.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), server_default=None)
