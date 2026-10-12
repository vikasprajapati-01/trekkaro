import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
DEPARTURE_TIME = datetime.time(6, 0)  # every batch departs at 06:00 IST on its start_date


def departure_datetime(start_date: datetime.date) -> datetime.datetime:
    return datetime.datetime.combine(start_date, DEPARTURE_TIME, tzinfo=IST)


def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)