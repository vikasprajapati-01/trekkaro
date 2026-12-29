"""Only serve embeddings synchronized with the current catalogue."""
from alembic import op
import sqlalchemy as sa

revision = "18a02c35bf91"
down_revision = "680b693d12dc"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("treks", sa.Column("embedding_status", sa.String(), server_default="pending", nullable=False))
    op.add_column("treks", sa.Column("embedding_claim", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("treks", "embedding_claim")
    op.drop_column("treks", "embedding_status")
