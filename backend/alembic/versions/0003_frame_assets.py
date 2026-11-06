"""Store body frames and registered image hosts."""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sites", sa.Column("asset_domains", postgresql.ARRAY(sa.Text()),
                                    nullable=False, server_default=sa.text("'{}'")))
    op.add_column("raw_postings", sa.Column("frame_html_path", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("raw_postings", "frame_html_path")
    op.drop_column("sites", "asset_domains")
