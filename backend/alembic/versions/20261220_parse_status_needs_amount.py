"""Add parse_status 'needs_amount' for BTN drafts without an amount (D-046).

Revision ID: 20261220_needs_amount
Revises: 20261122_recurring_bills
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261220_needs_amount"
down_revision: str | None = "20261122_recurring_bills"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE parse_status ADD VALUE IF NOT EXISTS 'needs_amount'")


def downgrade() -> None:
    # Postgres tidak bisa menghapus nilai enum; cukup pastikan tidak ada data yang memakainya.
    remaining = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM raw_notifications WHERE parse_status::text = 'needs_amount'")
    )
    if remaining:
        raise RuntimeError("Isi nominal atau buang draf BTN (needs_amount) sebelum downgrade")
