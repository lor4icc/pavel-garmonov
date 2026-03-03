"""Маршруты REST API для задач и метрик."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import Delivery, Task
from app.schemas.task import DispatchResponse, MetricsResponse, TaskCreate, TaskCreateResponse, TaskDetails, TaskVersionOut
from app.services.task_service import calculate_metrics, create_task, dispatch_task

router = APIRouter()


@router.post("/tasks", response_model=TaskCreateResponse)
def create_task_endpoint(payload: TaskCreate, db: Session = Depends(get_db)) -> TaskCreateResponse:
    try:
        task = create_task(db, payload)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return TaskCreateResponse(task_id=task.id, versions=[TaskVersionOut(role=v.role, text=v.text) for v in task.versions])


@router.get("/tasks/{task_id}", response_model=TaskDetails)
def get_task(task_id: int, db: Session = Depends(get_db)) -> TaskDetails:
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    deliveries = db.scalars(select(Delivery).where(Delivery.task_id == task_id)).all()
    return TaskDetails(
        id=task.id,
        source=task.source,
        raw_text=task.raw_text,
        task_type=task.task_type,
        priority=task.priority.value,
        meta=task.meta,
        extracted_fields=task.extracted_fields,
        versions=[TaskVersionOut(role=v.role, text=v.text) for v in task.versions],
        deliveries=[
            {
                "id": d.id,
                "role": d.role,
                "status": d.status.value,
                "chat_id": d.chat_id,
                "message_id": d.message_id,
                "sent_at": d.sent_at,
                "acknowledged_at": d.acknowledged_at,
                "done_at": d.done_at,
            }
            for d in deliveries
        ],
    )


@router.post("/tasks/{task_id}/dispatch", response_model=DispatchResponse)
async def dispatch_task_endpoint(task_id: int, db: Session = Depends(get_db)) -> DispatchResponse:
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    try:
        sent_count = await dispatch_task(db, task)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return DispatchResponse(task_id=task_id, sent_count=sent_count)


@router.get("/metrics", response_model=MetricsResponse)
def metrics_endpoint(
    from_date: datetime | None = Query(default=None, alias="from"),
    to_date: datetime | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
) -> MetricsResponse:
    metrics = calculate_metrics(db, from_date, to_date)
    return MetricsResponse(from_date=from_date, to_date=to_date, **metrics)
