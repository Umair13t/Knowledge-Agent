"""add_hnsw_vector_index

Revision ID: 5c8eba35b924
Revises: 8f139ce5efd6
Create Date: 2026-12-14 14:11:15.234515

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "5c8eba35b924"
down_revision: Union[str, Sequence[str], None] = "8f139ce5efd6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


from alembic import op


def upgrade() -> None:
    op.create_index(
        "ix_document_chunks_embedding_hnsw",
        "document_chunks",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
        postgresql_with={
            "m": 16,
            "ef_construction": 64,
        },
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_chunks_embedding_hnsw",
        table_name="document_chunks",
    )
