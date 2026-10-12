import asyncio
from decimal import Decimal, ROUND_HALF_UP
import razorpay
from app.core.config import settings

client = razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))


def to_paise(amount_rupees) -> int:
    # Razorpay works in paise (integers), never floats
    return int((Decimal(str(amount_rupees)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


async def create_order(amount_rupees, receipt: str) -> dict:
    payload = {"amount": to_paise(amount_rupees), "currency": "INR", "receipt": receipt}
    return await asyncio.to_thread(client.order.create, payload)


def verify_signature(order_id: str, payment_id: str, signature: str) -> bool:
    try:
        client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
        })
        return True
    except razorpay.errors.SignatureVerificationError:
        return False


async def refund_payment(payment_id: str, amount_rupees) -> dict:
    return await asyncio.to_thread(
        client.payment.refund, payment_id, {"amount": to_paise(amount_rupees)}
    )