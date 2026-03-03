"""Smoke-тесты основных API-эндпоинтов."""


def test_create_and_get_task(client) -> None:
    create_resp = client.post(
        "/tasks",
        json={
            "source": "mes",
            "raw_text": "Участок B2 заказ 77 материал медь простой линии",
            "priority": "high",
            "task_type": "downtime",
            "extracted_fields": {"order_number": "77"},
            "meta": {"shift": "night"},
        },
    )
    assert create_resp.status_code == 200
    task_id = create_resp.json()["task_id"]

    get_resp = client.get(f"/tasks/{task_id}")
    assert get_resp.status_code == 200
    payload = get_resp.json()
    assert payload["task_type"] == "downtime"
    assert len(payload["versions"]) == 3
    assert payload["extracted_fields"]["order_number"] == "77"


def test_dispatch_without_token_returns_400(client) -> None:
    create_resp = client.post(
        "/tasks",
        json={
            "source": "mes",
            "raw_text": "Участок B2 заказ 77 материал медь простой линии",
            "priority": "high",
            "meta": {},
        },
    )
    task_id = create_resp.json()["task_id"]
    resp = client.post(f"/tasks/{task_id}/dispatch")
    assert resp.status_code == 400


def test_metrics_endpoint(client) -> None:
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "need_clarification_count" in resp.json()
