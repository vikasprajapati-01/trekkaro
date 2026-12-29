import datetime
import json
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.models.booking import Booking, PaymentEvent
from app.models.trek_batch import TrekBatch
from app.services import razorpay_service as gateway
from tests.helpers import auth
from tests.test_planned_treks import PLAN_BODY

BOOKINGS = "/api/v1/bookings/"
WEBHOOK = "/api/v1/webhooks/razorpay"
ORDER = {"id": "order_123", "amount": 500000, "currency": "INR"}
PAYMENT = {"id": "pay_123", "order_id": ORDER["id"], "amount": 500000,
           "currency": "INR", "status": "captured", "captured": True}
PROOF = {"razorpay_order_id": ORDER["id"], "razorpay_payment_id": PAYMENT["id"],
         "razorpay_signature": "mocked"}


@pytest.fixture
async def pending(client, db, test_batch, user_token):
    body = {"batch_id": str(test_batch.id), "participant_count": 1, "checkout_key": str(uuid4())}
    with patch.object(gateway, "create_order", return_value=ORDER) as create:
        first = await client.post(BOOKINGS, headers=auth(user_token), json=body)
        again = await client.post(BOOKINGS, headers=auth(user_token), json=body)
        assert first.status_code == again.status_code == 201
        assert first.json() == again.json()
        create.assert_awaited_once()
    return await db.get(Booking, UUID(first.json()["booking_id"]))


async def event(client, kind, data, event_id="evt1", timestamp=None):
    name = "refund" if kind.startswith("refund.") else "payment"
    raw = json.dumps({"event": kind, "payload": {name: {"entity": data}},
                      "created_at": timestamp or int(datetime.datetime.now().timestamp())}).encode()
    headers = {"X-Razorpay-Event-Id": event_id, "X-Razorpay-Signature": "synthetic"}
    with patch.object(gateway.client.utility, "verify_webhook_signature", return_value=True) as verify:
        result = await client.post(WEBHOOK, content=raw, headers=headers)
        verify.assert_called_once_with(raw.decode(), "synthetic", "dummy")
        return result


async def test_webhook_recovers_missing_browser_and_ignores_duplicates(client, pending, db, test_batch):
    assert (await client.post(WEBHOOK, content=b"{}")).status_code == 400
    assert (await event(client, "payment.captured", PAYMENT)).status_code == 200
    assert (await event(client, "payment.captured", PAYMENT)).json()["status"] == "duplicate"
    failed = dict(PAYMENT, status="failed", captured=False)
    assert (await event(client, "payment.failed", failed, "evt2")).status_code == 200
    await db.refresh(pending)
    await db.refresh(test_batch)
    assert pending.status == "booked" and test_batch.seats_available == 9
    assert len((await db.scalars(select(PaymentEvent))).all()) == 2


async def test_callback_timeout_then_reconcile(client, pending, user_token, test_batch, db):
    url = BOOKINGS + str(pending.id)
    headers = auth(user_token)
    with patch.object(gateway, "verify_signature", return_value=True), \
            patch.object(gateway, "fetch_payment", side_effect=TimeoutError):
        assert (await client.post(url + "/verify-payment", headers=headers, json=PROOF)).status_code == 503
    assert (await client.get(BOOKINGS, headers=headers)).json()[0]["status"] == "pending"
    with patch.object(gateway, "order_payments", return_value=[PAYMENT]):
        assert (await client.post(url + "/reconcile", headers=headers)).json()["status"] == "booked"
    await db.refresh(test_batch)
    assert test_batch.seats_available == 9


async def test_delayed_webhook_respects_original_capture_time(client, pending, db, user_token):
    now = datetime.datetime.utcnow()
    pending.checkout_expires_at = now - datetime.timedelta(seconds=3)
    await db.commit()
    when = int(now.replace(tzinfo=datetime.timezone.utc).timestamp()) - 10
    with patch.object(gateway, "order_payments", return_value=[dict(PAYMENT, created_at=when)]):
        url = BOOKINGS + str(pending.id) + "/reconcile"
        response = await client.post(url, headers=auth(user_token))
        assert response.json()["payment_status"] == "capture_time_unknown"
        assert response.json()["amount_paid"] == 5000
    assert (await event(client, "payment.captured", PAYMENT, timestamp=when)).status_code == 200
    assert pending.status == "booked"


async def test_one_provider_payment_cannot_confirm_two_orders(client, pending, db, user_token, test_batch):
    assert (await event(client, "payment.captured", PAYMENT)).status_code == 200
    second = Booking(batch_id=test_batch.id, user_id=pending.user_id, participant_count=1,
                     status="pending", razorpay_order_id="order_456", total_amount=5000)
    db.add(second)
    await db.commit()
    invalid = dict(PAYMENT, order_id=second.razorpay_order_id)
    response = await event(client, "payment.captured", invalid, "event-conflict")
    assert response.status_code == 409
    await db.refresh(test_batch)
    assert test_batch.seats_available == 9


@pytest.mark.parametrize("change", [
    {"currency": "USD"}, {"status": "authorized", "captured": False},
    {"order_id": "order_other"}, {"amount_refunded": 100}, {"id": "pay_other"},
])
async def test_unsuitable_payment_never_books(client, pending, user_token, test_batch, db, change):
    with patch.object(gateway, "verify_signature", return_value=True), \
            patch.object(gateway, "fetch_payment", return_value=dict(PAYMENT, **change)):
        res = await client.post(BOOKINGS + str(pending.id) + "/verify-payment",
                                headers=auth(user_token), json=PROOF)
        assert res.status_code in {200, 400}
    await db.refresh(test_batch)
    await db.refresh(pending)
    assert pending.status == "pending" and test_batch.seats_available == 10


@pytest.mark.parametrize("reason", ["expired", "departed", "amount", "sold_out"])
async def test_full_refund_and_unknown_outcome_recovery(client, pending, user_token, test_batch, db, reason):
    payment = PAYMENT.copy()
    if reason == "expired":
        pending.checkout_expires_at = datetime.datetime.utcnow() - datetime.timedelta(minutes=1)
    elif reason == "departed":
        test_batch.start_date = datetime.date.today() - datetime.timedelta(days=1)
    elif reason == "amount":
        payment["amount"] = 499900
    else:
        test_batch.seats_available = 0
    await db.commit()
    with patch.object(gateway, "refund_payment", side_effect=TimeoutError) as refund:
        assert (await event(client, "payment.captured", payment)).status_code == 200
        assert (await event(client, "payment.captured", payment, "repeat")).status_code == 200
        await db.refresh(pending)
        refund.assert_awaited_once_with("pay_123", Decimal(payment["amount"]) / 100, pending.refund_receipt)
    assert pending.status == "cancelled" and pending.payment_status == "refund_unknown"
    assert pending.refund_amount == pending.amount_paid
    result = {"payment_id": "pay_123", "id": "rfnd_123", "status": "processed",
              "amount": payment["amount"], "currency": "INR", "receipt": pending.refund_receipt}
    with patch.object(gateway, "payment_refunds", return_value=[result]):
        res = await client.post(BOOKINGS + str(pending.id) + "/reconcile", headers=auth(user_token))
    assert res.json()["payment_status"] == "refunded"
    assert pending.razorpay_refund_id == result["id"]


async def test_cancel_once_and_wait_for_provider_completion(client, pending, user_token, db, test_batch):
    assert (await event(client, "payment.captured", PAYMENT)).status_code == 200
    result = {"payment_id": "pay_123", "id": "rfnd_123", "status": "pending",
              "amount": 450000, "currency": "INR"}

    async def submit(payment_id, amount, receipt):
        return dict(result, receipt=receipt)

    url = BOOKINGS + str(pending.id) + "/cancel"
    with patch.object(gateway, "refund_payment", AsyncMock(side_effect=submit)) as refund:
        for _ in range(2):
            res = await client.post(url, headers=auth(user_token))
            assert res.json()["payment_status"] == "refund_processing"
        refund.assert_awaited_once()
    done = dict(result, receipt=pending.refund_receipt, status="processed")
    assert (await event(client, "refund.processed", done, "evt2")).status_code == 200
    assert (await event(client, "refund.created", dict(done, status="pending"), "evt3")).status_code == 200
    await db.refresh(test_batch)
    assert pending.payment_status == "partially_refunded" and test_batch.seats_available == 10


async def test_admin_retry_requires_verified_failure(client, pending, user_token, admin_token):
    assert (await event(client, "payment.captured", PAYMENT)).status_code == 200
    failed = {"id": "rfnd_failed", "payment_id": PAYMENT["id"], "status": "failed",
              "amount": 450000, "currency": "INR"}

    async def fail(payment_id, amount, receipt):
        failed["receipt"] = receipt
        return failed

    with patch.object(gateway, "refund_payment", side_effect=fail):
        cancelled = await client.post(BOOKINGS + str(pending.id) + "/cancel", headers=auth(user_token))
    assert cancelled.json()["payment_status"] == "refund_failed"
    url = f"/api/v1/admin/bookings/{pending.id}/retry-refund"
    assert (await client.post(url, headers=auth(user_token))).status_code == 403
    with patch.object(gateway, "payment_refunds", return_value=[]):
        assert (await client.post(url, headers=auth(admin_token))).status_code == 409

    async def retry(payment_id, amount, receipt):
        assert receipt != failed["receipt"]
        return dict(failed, id="rfnd_success", status="processed", receipt=receipt)

    with patch.object(gateway, "payment_refunds", return_value=[failed]), \
            patch.object(gateway, "refund_payment", side_effect=retry) as send:
        assert (await client.post(url, headers=auth(admin_token))).json()["payment_status"] == "partially_refunded"
        assert (await client.post(url, headers=auth(admin_token))).status_code == 409
        send.assert_awaited_once()


async def test_only_explicitly_approved_community_request_can_be_free(
    client, db, user_token, admin_token, test_trek, test_batch
):
    admin = auth(admin_token)
    owner = auth(user_token)
    start = datetime.date.today() + datetime.timedelta(days=15)
    end = start + datetime.timedelta(days=3)
    batch = {"start_date": str(start), "end_date": str(end), "price": 0, "seats_total": 2}
    create = await client.post(f"/api/v1/admin/treks/{test_trek.id}/batches", headers=admin, json=batch)
    assert create.status_code == 422
    edit = await client.put(f"/api/v1/admin/batches/{test_batch.id}", headers=admin, json={"price": 0})
    assert edit.status_code == 422
    fraction = dict(PLAN_BODY, expected_cost=0.004)
    assert (await client.post("/api/v1/planned-treks/", headers=owner, json=fraction)).status_code == 422
    plan = dict(PLAN_BODY, expected_cost=0, planned_start_date=str(start), planned_end_date=str(end))
    created = await client.post("/api/v1/planned-treks/", headers=owner, json=plan)
    plan_id = created.json()["id"]
    await client.post(f"/api/v1/planned-treks/{plan_id}/submit", headers=owner)
    approve = f"/api/v1/admin/planned-treks/{plan_id}/approve"
    assert (await client.post(approve, headers=admin)).status_code == 400
    approved = await client.post(approve + "?approve_free=true", headers=admin)
    batch_id = approved.json()["batch_id"]
    body = {"batch_id": batch_id, "participant_count": 2, "checkout_key": str(uuid4())}
    booked = await client.post(BOOKINGS, headers=owner, json=body)
    assert booked.status_code == 201 and booked.json()["free"]
    assert (await client.post(BOOKINGS, headers=owner, json=body)).json() == booked.json()
    row = await db.get(TrekBatch, UUID(batch_id))
    assert row.seats_available == 0
    cancel = await client.post(BOOKINGS + booked.json()["booking_id"] + "/cancel", headers=owner)
    assert cancel.json()["status"] == "cancelled"
    await db.refresh(row)
    assert row.seats_available == 2


async def test_admin_and_owner_see_expired_checkout(client, db, pending, admin_token, user_token):
    pending.checkout_expires_at = datetime.datetime.utcnow() - datetime.timedelta(seconds=1)
    await db.commit()
    url = "/api/v1/admin/bookings"
    owner = await client.get(BOOKINGS + str(pending.id), headers=auth(user_token))
    assert owner.json()["status"] == "expired"
    rows = await client.get(url + "?status=expired&limit=1", headers=auth(admin_token))
    assert rows.json()[0]["status"] == "expired"
    assert (await client.get(url + "?status=pending", headers=auth(admin_token))).json() == []
    assert (await client.get(url + "?offset=1", headers=auth(admin_token))).json() == []

@pytest.mark.parametrize("quote", [{"expected_total_paise": 400000}, {"expected_start_date": "2000-01-01"}])
async def test_changed_quote_never_starts_checkout(client, user_token, test_batch, quote):
    body = {"batch_id": str(test_batch.id), "participant_count": 1, **quote}
    with patch.object(gateway, "create_order") as create:
        result = await client.post(BOOKINGS, headers=auth(user_token), json=body)
        assert result.status_code == 409
        create.assert_not_awaited()


async def test_pending_order_preserves_dates_and_failed_payment_can_recover(
    client, pending, test_batch, admin_token, user_token, db,
):
    edit = await client.put(f"/api/v1/admin/batches/{test_batch.id}", headers=auth(admin_token),
                            json={"end_date": (test_batch.end_date + datetime.timedelta(days=1)).isoformat()})
    assert edit.status_code == 409
    url = BOOKINGS + str(pending.id)
    with patch.object(gateway, "order_payments", return_value=[dict(PAYMENT, status="failed", captured=False)]):
        result = await client.post(url + "/reconcile", headers=auth(user_token))
        assert result.json()["payment_status"] == "payment_failed"
    assert (await event(client, "payment.captured", PAYMENT)).status_code == 200
    with patch.object(gateway, "refund_payment") as refund:
        result = await client.post(url + "/cancel?expected_refund_percent=80", headers=auth(user_token))
        assert result.status_code == 409
        refund.assert_not_awaited()
    await db.refresh(test_batch)
    assert test_batch.seats_available == 9
    assert (await client.get(url, headers=auth(user_token))).json()["status"] == "booked"

