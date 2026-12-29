import datetime
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
DEPARTURE_TIME = datetime.time(6, 0)  # every batch departs at 06:00 IST on its start_date

LATE_CANCEL_WINDOW = datetime.timedelta(hours=12)
NORMAL_REFUND_PERCENT = 90
LATE_REFUND_PERCENT = 80


def departure_datetime(start_date: datetime.date) -> datetime.datetime:
    return datetime.datetime.combine(start_date, DEPARTURE_TIME, tzinfo=IST)


def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)


def next_start_date(now: datetime.datetime | None = None) -> datetime.date:
    local = (now or now_ist()).astimezone(IST)
    return local.date() + datetime.timedelta(days=int(local.time() >= DEPARTURE_TIME))


def refund_quote(amount_paid, start_date: datetime.date, now: datetime.datetime | None = None):
    """Returns (refund_amount, percent), or None if the trek has already departed."""
    remaining = departure_datetime(start_date) - (now or now_ist())
    if remaining <= datetime.timedelta(0):
        return None
    percent = LATE_REFUND_PERCENT if remaining < LATE_CANCEL_WINDOW else NORMAL_REFUND_PERCENT
    refund = (Decimal(amount_paid) * percent / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return refund, percent
