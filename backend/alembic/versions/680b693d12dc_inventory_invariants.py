"""Reject invalid inventory and duplicate approvals without altering business rows."""
from alembic import op
import sqlalchemy as sa

revision = "680b693d12dc"
down_revision = "54b6d409ef22"
branch_labels = None
depends_on = None

CHECKS = [
    ("trek_batches", "ck_capacity", "seats_total > 0 AND seats_available BETWEEN 0 AND seats_total"),
    ("trek_batches", "ck_batch_dates", "end_date >= start_date"),
    ("trek_batches", "ck_price", "price >= 0 AND (NOT approved_free OR price = 0)"),
    ("bookings", "ck_participants", "participant_count > 0"),
    ("bookings", "ck_booking_money", "total_amount >= 0 AND amount_paid >= 0 AND refund_amount BETWEEN 0 AND amount_paid"),
    ("bookings", "ck_booking_state", "status IN ('pending','booked','cancelled')"),
    ("bookings", "ck_payment_state", "payment_status IN ('order_creating','order_unknown','unpaid','paid','free','payment_failed','capture_time_unknown','reconciliation_required','refund_requested','refund_submitting','refund_processing','refund_unknown','refund_failed','refunded','partially_refunded')"),
    ("planned_treks", "ck_plan_values", "participant_count > 0 AND likes_count >= 0 AND expected_cost >= 0"),
    ("planned_treks", "ck_plan_dates", "planned_end_date >= planned_start_date"),
    ("planned_treks", "ck_visibility", "visibility IN ('private','public')"),
    ("planned_treks", "ck_plan_state", "status IN ('draft','submitted','approved','rejected')"),
]
INDEXES = [
    ("trek_batches", "ix_trek_batches_trek_id_start_date", ["trek_id","start_date"]),
    ("bookings", "ix_bookings_user_id_created_at", ["user_id","created_at"]),
    ("itinerary_stops", "ix_itinerary_stops_planned_trek_id_stop_order", ["planned_trek_id","stop_order"]),
    ("planned_trek_participants", "ix_planned_trek_participants_planned_trek_id", ["planned_trek_id"]),
    ("participants", "ix_participants_booking_id", ["booking_id"]),
]


def upgrade() -> None:
    # PostgreSQL validates existing rows. Any conflict aborts the migration.
    for table, name, condition in CHECKS:
        op.create_check_constraint(name, table, condition)
    op.create_unique_constraint("uq_trek_source", "treks", ["source_planned_trek_id"])
    for table, name, fields in INDEXES:
        op.create_index(name, table, fields)
    op.alter_column("treks", "altitude", existing_type=sa.Integer(), nullable=True)
    op.alter_column("treks", "season", existing_type=sa.String(), nullable=True)


def downgrade() -> None:
    # A downgrade needs verified metadata for every newly approved trek first.
    op.alter_column("treks", "season", existing_type=sa.String(), nullable=False)
    op.alter_column("treks", "altitude", existing_type=sa.Integer(), nullable=False)
    for table, name, _ in INDEXES:
        op.drop_index(name, table_name=table)
    op.drop_constraint("uq_trek_source", "treks", type_="unique")
    for table, name, _ in CHECKS:
        op.drop_constraint(name, table, type_="check")
