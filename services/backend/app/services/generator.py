"""Генератор сообщений по шаблонам и правилам."""
import re
from datetime import datetime

TASK_TYPE_RULES = {
    "quality_issue": ["брак", "дефект", "несоответств"],
    "downtime": ["простой", "останов", "авар"],
    "change_request": ["измен", "перенастрой", "корректиров"],
}


def detect_task_type(raw_text: str) -> str:
    """Определяет тип задачи по ключевым словам."""

    lowered = raw_text.lower()
    for task_type, keywords in TASK_TYPE_RULES.items():
        if any(word in lowered for word in keywords):
            return task_type
    return "change_request"


def extract_fields(raw_text: str) -> dict:
    """Извлекает базовые реквизиты через регулярные выражения."""

    fields = {
        "section": _extract(r"участок\s*[:№-]?\s*([\w-]+)", raw_text),
        "order_number": _extract(r"заказ\s*№?\s*([\w/-]+)", raw_text),
        "date": _extract(r"(\d{2}\.\d{2}\.\d{4})", raw_text),
        "material": _extract(r"материал\s*[:№-]?\s*([\w-]+)", raw_text),
    }
    return {k: v for k, v in fields.items() if v}


def _extract(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return match.group(1) if match else None


def generate_versions(task_type: str, raw_text: str, extracted_fields: dict) -> dict[str, str]:
    """Создаёт три версии сообщения для разных ролей."""

    context = _format_context(extracted_fields)
    worker = (
        f"[Рабочий] Тип: {task_type}.\n"
        "Чек-лист:\n"
        "1) Проверить место выполнения задачи.\n"
        "2) Зафиксировать параметры и отклонения.\n"
        "3) Выполнить корректирующие действия.\n"
        f"Параметры: {context}.\n"
        "Контроль: подтвердить выполнение кнопкой 'Выполнено'."
    )
    economist = (
        f"[Экономист] Событие: {task_type}.\n"
        f"Что произошло: {raw_text[:180]}.\n"
        "Влияние: возможный сдвиг выпуска и доп.затраты на корректировку.\n"
        f"Для учета нужны реквизиты: {context}."
    )
    manager = (
        f"[Руководитель] Статус: новая задача типа {task_type}.\n"
        "Риск: задержка выполнения производственного плана.\n"
        f"Дедлайн: {datetime.utcnow().strftime('%d.%m.%Y %H:%M UTC')}.\n"
        "Ответственный: назначается по участку из реквизитов."
    )
    return {"worker": worker, "economist": economist, "manager": manager}


def _format_context(fields: dict) -> str:
    if not fields:
        return "не определены"
    return "; ".join([f"{k}={v}" for k, v in fields.items()])
