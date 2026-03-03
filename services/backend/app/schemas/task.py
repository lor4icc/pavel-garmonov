"""Pydantic-схемы API задач и метрик."""
from datetime import datetime

from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    source: str
    raw_text: str
    priority: str = "medium"
    task_type: str | None = None
    extracted_fields: dict = Field(default_factory=dict)
    meta: dict = Field(default_factory=dict)


class TaskVersionOut(BaseModel):
    role: str
    text: str


class TaskCreateResponse(BaseModel):
    task_id: int
    versions: list[TaskVersionOut]


class DeliveryOut(BaseModel):
    id: int
    role: str
    status: str
    chat_id: int
    message_id: int | None
    sent_at: datetime | None
    acknowledged_at: datetime | None
    done_at: datetime | None


class TaskDetails(BaseModel):
    id: int
    source: str
    raw_text: str
    task_type: str
    priority: str
    meta: dict
    extracted_fields: dict
    versions: list[TaskVersionOut]
    deliveries: list[DeliveryOut]


class DispatchResponse(BaseModel):
    task_id: int
    sent_count: int


class MetricsResponse(BaseModel):
    from_date: datetime | None
    to_date: datetime | None
    median_sent_to_ack_seconds: float | None
    median_ack_to_done_seconds: float | None
    need_clarification_count: int
    without_ack_over_24h: int
