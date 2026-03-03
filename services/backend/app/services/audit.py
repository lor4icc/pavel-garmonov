"""Сервис записи событий в audit_log."""
import logging

from sqlalchemy.orm import Session

from app.models.entities import AuditEvent, AuditLog

logger = logging.getLogger(__name__)


def write_audit(db: Session, event_type: AuditEvent, payload: dict, task_id: int | None = None, delivery_id: int | None = None) -> None:
    """Записывает событие и дублирует его в JSON-лог."""

    item = AuditLog(task_id=task_id, delivery_id=delivery_id, event_type=event_type, payload=payload)
    db.add(item)
    db.commit()
    logger.info("audit_event", extra={"event_type": event_type, "task_id": task_id, "delivery_id": delivery_id})
