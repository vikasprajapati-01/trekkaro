"""Real commits and separate connections. All payment facts are synthetic."""
import asyncio
import datetime
import time
from collections import Counter
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select

from app.api.v1.endpoints.admin import update_batch
from app.models.booking import Booking
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.user import User
from app.schemas.trek import BatchUpdate
from app.services import booking_service as service
from app.services import razorpay_service as gateway


@pytest.fixture
async def inventory(independent_sessions):
    user = User(id=uuid4(), email=f"{uuid4()}@example.com", name="Inventory", email_verified=True)
    trek = Trek(id=uuid4(), name="Synthetic", description="Test", region="Test", difficulty="Easy",
                altitude=1000, duration_days=1, season="Spring")
    start = datetime.date.today() + datetime.timedelta(days=45)
    batch = TrekBatch(id=uuid4(), trek_id=trek.id, start_date=start, end_date=start,
                      price=100, seats_total=1, seats_available=1)

    async def seed(count, capacity):
        batch.seats_total = batch.seats_available = capacity
        bookings = [Booking(id=uuid4(), user_id=user.id, batch_id=batch.id, participant_count=1,
                            status="pending", total_amount=100, razorpay_order_id=f"order_{uuid4().hex}")
                    for _ in range(count)]
        async with independent_sessions.begin() as db:
            db.add_all([user, trek])
            await db.flush()
            db.add(batch)
            await db.flush()
            db.add_all(bookings)
        return batch, bookings

    try:
        yield seed
    finally:
        async with independent_sessions.begin() as db:
            await db.execute(delete(Booking).where(Booking.batch_id == batch.id))
            await db.execute(delete(TrekBatch).where(TrekBatch.id == batch.id))
            await db.execute(delete(Trek).where(Trek.id == trek.id))
            await db.execute(delete(User).where(User.id == user.id))


async def confirm(factory, booking):
    payment = {"id": f"pay_{booking.id.hex}", "order_id": booking.razorpay_order_id,
               "status": "captured", "captured": True, "amount": 10000, "currency": "INR"}
    async with factory() as db:
        return await service.apply_payment(db, booking.id, payment)


async def refund(payment_id, amount, receipt):
    return {"id": f"rfnd_{receipt}", "payment_id": payment_id, "status": "pending",
            "amount": gateway.to_paise(amount), "currency": "INR", "receipt": receipt}


@pytest.mark.parametrize("attempts,capacity", [(10, 1), (50, 8), (100, 20)])
async def test_excess_demand(inventory, independent_sessions, attempts, capacity, capsys):
    batch, bookings = await inventory(attempts, capacity)
    start = time.perf_counter()
    with patch.object(gateway, "refund_payment", side_effect=refund) as send:
        await asyncio.wait_for(asyncio.gather(*[
            confirm(independent_sessions, booking) for booking in bookings
        ]), timeout=90)
    elapsed = time.perf_counter() - start
    async with independent_sessions() as observer:
        rows = (await observer.scalars(select(Booking).where(Booking.batch_id == batch.id))).all()
        counts = Counter(row.payment_status for row in rows)
        remaining = (await observer.get(TrekBatch, batch.id)).seats_available
    assert counts == {"paid": capacity, "refund_processing": attempts - capacity}
    assert sum(row.participant_count for row in rows if row.status == "booked") == capacity
    assert remaining == 0 and send.await_count == attempts - capacity
    assert len({row.razorpay_payment_id for row in rows}) == attempts
    assert len({call.args[0] for call in send.await_args_list}) == send.await_count
    with capsys.disabled():
        print(f"Inventory attempts={attempts} paid={capacity} remaining={remaining} "
              f"sold_out={send.await_count} duplicate_refunds=0 elapsed={elapsed:.3f}s", flush=True)


async def test_simultaneous_verification_and_admin_resize(inventory, independent_sessions):
    batch, (booking,) = await inventory(1, 2)

    async def resize():
        async with independent_sessions() as db:
            await update_batch(batch.id, BatchUpdate(seats_total=4), db)

    await asyncio.gather(confirm(independent_sessions, booking), resize(), confirm(independent_sessions, booking))
    async with independent_sessions() as db:
        after = await db.get(TrekBatch, batch.id)
        assert (after.seats_total, after.seats_available) == (4, 3)


async def test_confirmation_and_cancel_race(inventory, independent_sessions):
    batch, (booking,) = await inventory(1, 1)

    async def cancel():
        async with independent_sessions() as db:
            try:
                await service.cancel(db, booking.id, booking.user_id)
            except HTTPException as exc:
                assert exc.status_code == 409  # cancellation arrived before capture

    with patch.object(gateway, "refund_payment", side_effect=refund) as send:
        await asyncio.gather(confirm(independent_sessions, booking), cancel())
        await asyncio.gather(cancel(), cancel(), confirm(independent_sessions, booking))
        send.assert_awaited_once()
    async with independent_sessions() as db:
        assert (await db.get(TrekBatch, batch.id)).seats_available == 1
        assert (await db.get(Booking, booking.id)).status == "cancelled"


async def test_provider_accepted_then_commit_failed(inventory, independent_sessions):
    batch, (booking,) = await inventory(1, 1)
    await confirm(independent_sessions, booking)
    accepted = []
    async with independent_sessions() as db:
        async def accept_then_disconnect(*args):
            accepted.append(await refund(*args))
            db.commit = failed_commit
            return accepted[0]

        async def failed_commit():
            raise ConnectionError("simulated disconnect")

        with patch.object(gateway, "refund_payment", side_effect=accept_then_disconnect):
            with pytest.raises(ConnectionError):
                await service.cancel(db, booking.id, booking.user_id)
    async with independent_sessions() as db:
        persisted = await db.get(Booking, booking.id)
        assert persisted.payment_status == "refund_submitting"
        with patch.object(gateway, "payment_refunds", return_value=accepted):
            recovered = await service.reconcile(db, persisted)
        assert recovered.razorpay_refund_id == accepted[0]["id"]
        assert recovered.payment_status == "refund_processing"
        assert (await db.get(TrekBatch, batch.id)).seats_available == 1
