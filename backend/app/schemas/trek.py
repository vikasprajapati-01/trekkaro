import uuid
import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class TrekOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    difficulty: str
    altitude: int | None
    duration_days: int
    season: str | None
    region: str
    tags: str | None = None


class AdminTrek(TrekOut):
    embedding_status: str


class Recommendation(TrekOut):
    reason: str


class CatalogueTrek(TrekOut):
    next_departure: datetime.date
    from_price: float
    available_seats: int


class TrekCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, str_max_length=8000)
    name: str
    description: str
    difficulty: str
    altitude: int = Field(ge=0)
    duration_days: int = Field(gt=0)
    season: str
    region: str
    tags: str | None = None


class TrekUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, str_max_length=8000)
    name: str | None = None
    description: str | None = None
    difficulty: str | None = None
    altitude: int | None = Field(default=None, ge=0)
    duration_days: int | None = Field(default=None, gt=0)
    season: str | None = None
    region: str | None = None
    tags: str | None = None


class BatchCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, str_max_length=8000)
    start_date: datetime.date
    end_date: datetime.date
    price: Decimal = Field(ge=1, max_digits=10, decimal_places=2)
    seats_total: int = Field(gt=0, le=2147483647)
    guide_name: str | None = None


class BatchUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, str_max_length=8000)
    start_date: datetime.date | None = None
    end_date: datetime.date | None = None
    price: Decimal | None = Field(default=None, ge=1, max_digits=10, decimal_places=2)
    seats_total: int | None = Field(default=None, gt=0, le=2147483647)
    guide_name: str | None = None


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trek_id: uuid.UUID
    start_date: datetime.date
    end_date: datetime.date
    price: float
    approved_free: bool = False
    seats_total: int
    seats_available: int
    guide_name: str | None = None


class TrekDetailOut(TrekOut):
    batches: list[BatchOut] = []
