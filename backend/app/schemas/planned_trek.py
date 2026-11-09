import uuid
import datetime
from pydantic import BaseModel, ConfigDict, Field


# --- Itinerary stops ---

class StopCreate(BaseModel):
    order: int = Field(ge=1)
    location: str
    notes: str | None = None
    planned_date: datetime.date | None = None


class StopUpdate(BaseModel):
    order: int | None = Field(default=None, ge=1)
    location: str | None = None
    notes: str | None = None
    planned_date: datetime.date | None = None


class StopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    planned_trek_id: uuid.UUID
    order: int
    location: str
    notes: str | None = None
    planned_date: datetime.date | None = None


# --- Planned trek ---

class PlannedTrekCreate(BaseModel):
    name: str
    description: str
    region: str
    start_point: str
    end_point: str
    planned_start_date: datetime.date
    planned_end_date: datetime.date
    difficulty: str
    expected_cost: float = Field(ge=0)
    participant_count: int = Field(ge=1)
    notes: str | None = None
    visibility: str = "private"           # private / public
    participant_names: list[str | None] = []


class PlannedTrekUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    region: str | None = None
    start_point: str | None = None
    end_point: str | None = None
    planned_start_date: datetime.date | None = None
    planned_end_date: datetime.date | None = None
    difficulty: str | None = None
    expected_cost: float | None = Field(default=None, ge=0)
    participant_count: int | None = Field(default=None, ge=1)
    notes: str | None = None
    visibility: str | None = None


class PlannedTrekOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: str
    region: str
    start_point: str
    end_point: str
    planned_start_date: datetime.date
    planned_end_date: datetime.date
    difficulty: str
    expected_cost: float
    participant_count: int
    notes: str | None = None
    visibility: str
    status: str
    likes_count: int
    stops: list[StopOut] = []
    participant_names: list[str | None] = []


class AdminPlannedTrekOut(PlannedTrekOut):
    """Same as PlannedTrekOut, used in admin list to make intent clear."""
    pass