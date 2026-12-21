"""one embedding per chunk AND model

`chunks.embedding` holds one vector per chunk, so trying another embedding model meant overwriting the
first (and a model with another size did not fit `vector(3072)`). Embeddings now live in
`chunk_embeddings (chunk_id, model)`: any number of models side by side, any dimensionality, nothing
overwritten. The existing embeddings are copied over; `chunks.embedding` and `chunks.embedding_model` stay
as they are (no longer written), so nothing is lost and the migration can be rolled back.

HNSW indexes need a fixed size, so each model gets its own partial index. Two are created here: the
original `text-embedding-3-large` (3072) and `qwen-3-vl-embedding-2b-sovereign` (2048). For another model:

    CREATE INDEX ix_chunk_embeddings_<name> ON chunk_embeddings
      USING hnsw ((embedding::halfvec(<dims>)) halfvec_cosine_ops) WHERE model = '<model>';

Without an index the search still works (a sequential scan), just slower on large registers.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-21
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEXED_MODELS = (
    ("text_embedding_3_large", "text-embedding-3-large", 3072),
    ("qwen_3_vl_embedding_2b_sovereign", "qwen-3-vl-embedding-2b-sovereign", 2048),
)


def upgrade() -> None:
    op.create_table(
        "chunk_embeddings",
        sa.Column("chunk_id", UUID(as_uuid=True), sa.ForeignKey("chunks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model", sa.Text, nullable=False),
        sa.Column("dims", sa.Integer, nullable=False),
        sa.Column("embedding", Vector(), nullable=False),  # no fixed size: it depends on the model
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("chunk_id", "model"),
    )
    op.execute(
        """
        INSERT INTO chunk_embeddings (chunk_id, model, dims, embedding)
        SELECT id, embedding_model, vector_dims(embedding), embedding
        FROM chunks
        WHERE embedding IS NOT NULL AND embedding_model IS NOT NULL
        """
    )
    for name, model, dims in INDEXED_MODELS:
        op.execute(
            f"CREATE INDEX ix_chunk_embeddings_{name} ON chunk_embeddings "
            f"USING hnsw ((embedding::halfvec({dims})) halfvec_cosine_ops) WHERE model = '{model}'"
        )


def downgrade() -> None:
    # chunks.embedding was never touched, so dropping the table loses only the embeddings of other models.
    op.drop_table("chunk_embeddings")
