"""Keep unavailable body fields null and record body provenance."""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TEXT_FIELDS = ("job_category", "career_type", "responsibilities", "requirements", "preferences")
ARRAY_FIELDS = ("required_skills", "preferred_skills")


def upgrade() -> None:
    op.add_column("parsed_postings", sa.Column("meta", postgresql.JSONB(), nullable=False,
                                               server_default=sa.text("'{}'")))
    op.add_column("jobs", sa.Column("body_status", sa.Text(), nullable=False, server_default="text"))
    for name in TEXT_FIELDS:
        op.alter_column("jobs", name, existing_type=sa.Text(), nullable=True)
    for name in ARRAY_FIELDS:
        op.alter_column("jobs", name, existing_type=postgresql.ARRAY(sa.Text()), nullable=True)


def downgrade() -> None:
    # Lossless downgrade is impossible once unknown values have been stored as null.
    # Let PostgreSQL reject NOT NULL if such rows exist instead of inventing replacements.
    for name in TEXT_FIELDS:
        op.alter_column("jobs", name, existing_type=sa.Text(), nullable=False)
    for name in ARRAY_FIELDS:
        op.alter_column("jobs", name, existing_type=postgresql.ARRAY(sa.Text()), nullable=False)
    op.drop_column("jobs", "body_status")
    op.drop_column("parsed_postings", "meta")
