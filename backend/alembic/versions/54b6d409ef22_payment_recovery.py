"""Persist checkout identity, payment events and refund progress."""
import sqlalchemy as sa
from alembic import op

revision = "54b6d409ef22"
down_revision = "10f3b8042db7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Fail before schema changes if older records need an owner-reviewed repair.
    duplicate = op.get_bind().scalar(sa.text("""
        SELECT EXISTS (SELECT 1 FROM bookings WHERE razorpay_payment_id IS NOT NULL
                       GROUP BY razorpay_payment_id HAVING count(*) > 1)
    """))
    if duplicate:
        raise RuntimeError("Resolve duplicate booking payment IDs before upgrading")
    op.create_unique_constraint("uq_booking_payment", "bookings", ["razorpay_payment_id"])
    op.add_column("bookings", sa.Column("checkout_key", sa.Uuid()))
    op.add_column("bookings", sa.Column("checkout_digest", sa.String(64)))
    op.add_column("bookings", sa.Column("checkout_expires_at", sa.DateTime()))
    op.add_column("trek_batches", sa.Column("approved_free", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_unique_constraint("uq_user_checkout", "bookings", ["user_id", "checkout_key"])
    op.add_column("bookings", sa.Column("refund_receipt", sa.String(32)))
    op.add_column("bookings", sa.Column("razorpay_refund_id", sa.String()))
    op.create_unique_constraint("uq_booking_refund", "bookings", ["razorpay_refund_id"])
    op.create_table(
        "payment_events",
        sa.Column("event_id", sa.String(128), primary_key=True),
        sa.Column("kind", sa.String(64), nullable=False),
        sa.Column("booking_id", sa.Uuid(), sa.ForeignKey("bookings.id"), nullable=False),
        sa.Column("received_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("payment_events")
    op.drop_column("trek_batches", "approved_free")
    op.drop_column("bookings", "checkout_expires_at")
    for name in ("uq_booking_refund", "uq_user_checkout", "uq_booking_payment"):
        op.drop_constraint(name, "bookings", type_="unique")
    for column in ("razorpay_refund_id", "refund_receipt", "checkout_digest", "checkout_key"):
        op.drop_column("bookings", column)
