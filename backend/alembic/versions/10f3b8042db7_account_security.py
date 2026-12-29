"""Add session revocation and email verification counters."""
import sqlalchemy as sa
from alembic import op

revision = "10f3b8042db7"
down_revision = "6263af36c681"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("otp_attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("otp_sent_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "otp_sent_at")
    op.drop_column("users", "otp_attempts")
    op.drop_column("users", "session_version")
