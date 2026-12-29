"""Real FastAPI routes on the disposable database, with deterministic provider doubles."""
import asyncio
from contextlib import ExitStack
from datetime import date, timedelta
from uuid import uuid4

import uvicorn
from sqlalchemy.ext.asyncio import async_sessionmaker

from tests.bootstrap import secure_process
from tests.providers import configure_test_app
from tests.provision import verified_engine


async def main(stack):
    targets, guard = secure_process()
    configure_test_app(stack, targets)
    engine = await verified_engine(targets)

    from app.db import session
    from app.main import app
    from app.api.v1.endpoints import auth
    from app.core.security import hash_password
    from app.models.trek import Trek
    from app.models.trek_batch import TrekBatch
    from app.models.review import Review
    from app.models.user import User
    from app.services import razorpay_service as gateway
    from app.ml.rag import generator

    session.async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with session.async_session.begin() as db:
        admin = User(name="Organizer", email="admin@example.com", email_verified=True,
                     role="admin", password_hash=hash_password("Synthetic-Admin-Only"))
        customer = User(name="Asha", email="asha@example.com", email_verified=True,
                        password_hash=hash_password("Synthetic-Test-Only"))
        trail = Trek(name="Dayara Bugyal", duration_days=4, region="Uttarakhand",
                     description="A meadow trail.", difficulty="Moderate", altitude=3500)
        db.add_all([admin, customer, trail])
        await db.flush()
        start = date.today() + timedelta(days=30)
        db.add(TrekBatch(trek_id=trail.id, start_date=start, end_date=start + timedelta(days=3),
                         seats_total=6, seats_available=6, price=4200))
        for name, region, level, days, seats, price in [
            ("Coorg Trails", "Western Ghats", "Moderate", 4, 3, 8000),
            ("Everest Base Camp", "Himalaya", "Hard", 14, 12, 45000),
        ]:
            trek = Trek(name=name, region=region, difficulty=level, duration_days=days,
                        description="Synthetic catalogue result")
            db.add(trek)
            await db.flush()
            db.add(TrekBatch(trek_id=trek.id, start_date=start, end_date=start + timedelta(days=days),
                             seats_total=seats, seats_available=seats, price=price))
        db.add(Review(user_id=admin.id, trek_id=trail.id, rating=4, text="Synthetic review"))

    # The real registration code still hashes and verifies the test email code.
    auth.generate_otp = lambda: "123456"
    auth.send_otp_email = noop
    auth.send_reset_email = noop
    gateway.verify_signature = lambda order, payment, signature: (
        payment == order.replace("order_", "pay_") and signature == "synthetic")
    gateway.create_order = order
    gateway.order_payments = payments
    gateway.fetch_payment = payment
    gateway.refund_payment = refund
    generator.client.models.generate_content = offline
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, access_log=False,
                                          proxy_headers=False, log_level="warning"))
    try:
        await server.serve()
    finally:
        await engine.dispose()
    if guard.attempts:
        raise RuntimeError("Unexpected external request")


orders = {}


async def noop(*args):
    pass


def offline(**kwargs):
    raise TimeoutError("Simulated provider outage")


async def order(amount, receipt):
    key = "order_" + uuid4().hex
    orders[key] = int(amount * 100)
    return {"id": key, "amount": orders[key], "currency": "INR"}


async def payment(key):
    order_id = key.replace("pay_", "order_")
    return {"id": key, "order_id": order_id, "currency": "INR", "amount": orders[order_id],
            "status": "captured", "captured": True}


async def payments(order_id):
    return [await payment(order_id.replace("order_", "pay_"))]


async def refund(payment_id, amount, receipt):
    return {"id": "rfnd_" + receipt, "currency": "INR", "amount": int(amount * 100),
            "payment_id": payment_id, "status": "processed", "receipt": receipt}


if __name__ == "__main__":
    with ExitStack() as mocks:
        asyncio.run(main(mocks))
