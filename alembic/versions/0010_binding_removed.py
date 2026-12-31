"""allow the binding of a removed row

A removed clause has nothing left to bind: its row carries the binding "—".

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-31
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ck_change_rows_binding"
OLD = "'normative', 'recommended', 'optional', 'informative', 'unchanged'"


def upgrade() -> None:
    op.drop_constraint(NAME, "change_rows", type_="check")
    op.create_check_constraint(NAME, "change_rows", f"binding in ({OLD}, '—')")


def downgrade() -> None:
    op.execute("update change_rows set binding = 'unchanged' where binding = '—'")
    op.drop_constraint(NAME, "change_rows", type_="check")
    op.create_check_constraint(NAME, "change_rows", f"binding in ({OLD})")
