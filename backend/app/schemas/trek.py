import uuid
import datetime
from pydantic import BaseModel, ConfigDict, Field


class TrekOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    difficulty: str
    altitude: int
    duration_days: int
    season: str
    region: str
    tags: str | None = None


class TrekCreate(BaseModel):
    name: str
    description: str
    difficulty: str
    altitude: int = Field(ge=0)
    duration_days: int = Field(gt=0)
    season: str
    region: str
    tags: str | None = None


class TrekUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    difficulty: str | None = None
    altitude: int | None = Field(default=None, ge=0)
    duration_days: int | None = Field(default=None, gt=0)
    season: str | None = None
    region: str | None = None
    tags: str | None = None


class BatchCreate(BaseModel):
    start_date: datetime.date
    end_date: datetime.date
    price: float = Field(ge=0)
    seats_total: int = Field(gt=0)
    guide_name: str | None = None


class BatchUpdate(BaseModel):
    start_date: datetime.date | None = None
    end_date: datetime.date | None = None
    price: float | None = Field(default=None, ge=0)
    seats_total: int | None = Field(default=None, gt=0)
    guide_name: str | None = None


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trek_id: uuid.UUID
    start_date: datetime.date
    end_date: datetime.date
    price: float
    seats_total: int
    seats_available: int
    guide_name: str | None = None


class TrekDetailOut(TrekOut):
    batches: list[BatchOut] = []