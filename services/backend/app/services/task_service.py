"""Сервисные операции с задачами, доставками и метриками."""
from datetime import datetime, timedelta
from statistics import median

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload
from telegram import Bot

from app.core.config import settings
from app.models.entities import AuditEvent, Delivery, DeliveryStatus, Priority, Task, TaskVersion
from app.schemas.task import TaskCreate
from app.services.audit import write_audit
from app.services.generator import detect_task_type, extract_fields, generate_versions


VALID_TASK_TYPES = {"quality_issue", "downtime", "change_request"}


def create_task(db: Session, payload: TaskCreate) -> Task:
    """Создает задачу и версии сообщений."""

    resolved_task_type = payload.task_type or detect_task_type(payload.raw_text)
    if resolved_task_type not in VALID_TASK_TYPES:
        resolved_task_type = "change_request"

    fields = extract_fields(payload.raw_text)
    fields.update(payload.extracted_fields)

    task = Task(
        source=payload.source,
        raw_text=payload.raw_text,
        priority=Priority(payload.priority),
        task_type=resolved_task_type,
        meta=payload.meta,
        extracted_fields=fields,
    )
    versions = generate_versions(resolved_task_type, payload.raw_text, fields)
    task.versions = [TaskVersion(role=role, text=text) for role, text in versions.items()]
    db.add(task)
    db.commit()
    db.refresh(task)
    write_audit(db, AuditEvent.created, {"source": task.source, "task_type": task.task_type}, task_id=task.id)
    return task


async def dispatch_task(db: Session, task: Task) -> int:
    """Отправляет версии задачи в Telegram по ролям."""

    chat_map = {
        "worker": settings.telegram_worker_chat_id,
        "economist": settings.telegram_economist_chat_id,
        "manager": settings.telegram_manager_chat_id,
    }

    if not settings.telegram_bot_token:
        raise ValueError("TELEGRAM_BOT_TOKEN не задан")

    fresh_task = db.scalar(select(Task).options(selectinload(Task.versions)).where(Task.id == task.id))
    if fresh_task is None:
        raise ValueError("Задача не найдена")

    bot = Bot(token=settings.telegram_bot_token)
    sent_count = 0

    for version in fresh_task.versions:
        chat_id = chat_map.get(version.role)
        if not chat_id:
            continue

        delivery = db.scalar(
            select(Delivery).where(
                Delivery.task_id == fresh_task.id,
                Delivery.version_id == version.id,
                Delivery.chat_id == chat_id,
            )
        )
        if delivery and delivery.status in {DeliveryStatus.sent, DeliveryStatus.acknowledged, DeliveryStatus.done}:
            continue

        if delivery is None:
            delivery = Delivery(
                task_id=fresh_task.id,
                version_id=version.id,
                role=version.role,
                chat_id=chat_id,
                status=DeliveryStatus.pending,
            )
            db.add(delivery)
            db.commit()
            db.refresh(delivery)

        from app.services.telegram_bot import build_keyboard

        message = await bot.send_message(chat_id=chat_id, text=version.text, reply_markup=build_keyboard(delivery.id))
        delivery.message_id = message.message_id
        delivery.status = DeliveryStatus.sent
        delivery.sent_at = datetime.utcnow()
        db.add(delivery)
        db.commit()
        write_audit(db, AuditEvent.dispatched, {"role": version.role, "chat_id": chat_id}, task_id=fresh_task.id, delivery_id=delivery.id)
        sent_count += 1

    return sent_count


def calculate_metrics(db: Session, from_date: datetime | None, to_date: datetime | None) -> dict:
    """Считает базовые метрики коммуникационного разрыва."""

    filters = []
    if from_date:
        filters.append(Delivery.created_at >= from_date)
    if to_date:
        filters.append(Delivery.created_at <= to_date)

    query = select(Delivery)
    if filters:
        query = query.where(and_(*filters))

    deliveries = db.scalars(query).all()

    sent_to_ack = [
        (d.acknowledged_at - d.sent_at).total_seconds()
        for d in deliveries
        if d.sent_at and d.acknowledged_at
    ]
    ack_to_done = [
        (d.done_at - d.acknowledged_at).total_seconds()
        for d in deliveries
        if d.done_at and d.acknowledged_at
    ]

    now = datetime.utcnow()
    without_ack_over_24h = sum(
        1
        for d in deliveries
        if d.sent_at and not d.acknowledged_at and d.sent_at < now - timedelta(hours=24)
    )

    return {
        "median_sent_to_ack_seconds": median(sent_to_ack) if sent_to_ack else None,
        "median_ack_to_done_seconds": median(ack_to_done) if ack_to_done else None,
        "need_clarification_count": sum(1 for d in deliveries if d.status == DeliveryStatus.need_clarification),
        "without_ack_over_24h": without_ack_over_24h,
    }
