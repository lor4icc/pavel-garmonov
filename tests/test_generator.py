"""Тесты генератора шаблонных сообщений."""
from app.services.generator import detect_task_type, extract_fields, generate_versions


def test_generator_builds_three_roles() -> None:
    raw = "Участок A1 заказ 42 материал сталь 10.10.2026 обнаружен брак"
    task_type = detect_task_type(raw)
    fields = extract_fields(raw)
    versions = generate_versions(task_type, raw, fields)

    assert task_type == "quality_issue"
    assert set(versions.keys()) == {"worker", "economist", "manager"}
    assert "section=A1" in versions["worker"]


def test_extract_fields_empty() -> None:
    fields = extract_fields("Нужно изменить настройки линии")
    assert fields == {}
