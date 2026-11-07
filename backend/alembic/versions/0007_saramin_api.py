"""Add official API collection mode and raw response storage."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sites", sa.Column("fetch_mode", sa.Text(), nullable=False, server_default="crawl"))
    op.create_check_constraint("ck_sites_fetch_mode", "sites", "fetch_mode IN ('crawl', 'api')")
    op.add_column("raw_postings", sa.Column("api_payload", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("raw_postings", "api_payload")
    op.drop_constraint("ck_sites_fetch_mode", "sites", type_="check")
    op.drop_column("sites", "fetch_mode")
