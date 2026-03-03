# InduTranslator (MVP, on-premise)

InduTranslator — on-premise MVP для диспетчеризации производственных задач:
- приём сырого текста задачи через REST,
- генерация 3 шаблонных версий сообщения (worker / economist / manager),
- отправка в Telegram,
- фиксация событий в БД и `audit_log`,
- расчёт базовых метрик коммуникационного разрыва.

---

## 1. Полная структура проекта

```text
.
├── docker-compose.yml
├── .env.example
├── README.md
├── services/
│   └── backend/
│       ├── Dockerfile
│       ├── requirements.txt
│       ├── alembic.ini
│       ├── alembic/
│       │   ├── env.py
│       │   ├── script.py.mako
│       │   └── versions/
│       │       └── 20261001_0001_init.py
│       └── app/
│           ├── main.py
│           ├── bot_runner.py
│           ├── api/routes.py
│           ├── core/{config.py,logging.py}
│           ├── db/{base.py,session.py}
│           ├── models/entities.py
│           ├── schemas/task.py
│           └── services/
│               ├── generator.py
│               ├── task_service.py
│               ├── telegram_bot.py
│               └── audit.py
└── tests/
    ├── conftest.py
    ├── test_api_smoke.py
    └── test_generator.py
```

---

## 2. Переменные окружения

Скопируйте шаблон:

```bash
cp .env.example .env
```

Заполните `.env`:

```env
POSTGRES_DB=indutranslator
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
DATABASE_URL=postgresql+psycopg2://postgres:postgres@db:5432/indutranslator

TELEGRAM_BOT_TOKEN=<токен_бота>
TELEGRAM_WORKER_CHAT_ID=<chat_id_для_worker>
TELEGRAM_ECONOMIST_CHAT_ID=<chat_id_для_economist>
TELEGRAM_MANAGER_CHAT_ID=<chat_id_для_manager>
```

### Как получить chat_id
1. Запустите бота и отправьте ему `/start`.
2. Напишите боту любое сообщение.
3. Получите `chat_id` через `getUpdates`:
   ```bash
   curl "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getUpdates"
   ```
4. Возьмите `message.chat.id` и заполните `.env`.

---

## 3. Запуск через Docker Compose

```bash
docker compose up --build
```

Сервисы:
- API: `http://localhost:8000`
- PostgreSQL: `localhost:5432`
- Telegram bot polling: контейнер `bot`

При старте контейнера `api` автоматически выполняются миграции Alembic.

---

## 4. Пошаговый сценарий использования

### Шаг 1. Создать задачу

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "source": "mes",
    "raw_text": "Участок A1 заказ 123 материал сталь 12.10.2026 обнаружен брак",
    "priority": "high",
    "task_type": "quality_issue",
    "extracted_fields": {"section": "A1"},
    "meta": {"shift": "day", "line": "L-03"}
  }'
```

Ответ содержит `task_id` и 3 версии текстов.

### Шаг 2. Проверить задачу и версии

```bash
curl http://localhost:8000/tasks/1
```

### Шаг 3. Отправить версии в Telegram

```bash
curl -X POST http://localhost:8000/tasks/1/dispatch
```

### Шаг 4. Обновить статус в Telegram-кнопках

В Telegram будут кнопки:
- `Подтверждаю` → `acknowledged`
- `Выполнено` → `done`
- `Нужно уточнение` → `need_clarification`

Каждое действие пишет запись в `audit_log`.

### Шаг 5. Получить метрики

```bash
curl "http://localhost:8000/metrics?from=2026-10-01T00:00:00&to=2026-10-31T23:59:59"
```

Возвращаются:
- `median_sent_to_ack_seconds`
- `median_ack_to_done_seconds`
- `need_clarification_count`
- `without_ack_over_24h`

---

## 5. Telegram-команды бота

- `/start` — регистрационное приветствие.
- `/dispatch <task_id>` — ручной запуск отправки задачи из Telegram.

---

## 6. REST API (краткий контракт)

### POST `/tasks`
Вход:
```json
{
  "source": "mes",
  "raw_text": "...",
  "priority": "low|medium|high",
  "task_type": "quality_issue|downtime|change_request",
  "extracted_fields": {"section": "A1"},
  "meta": {"shift": "day"}
}
```

Примечание:
- `task_type` опционален (если не передан — определяется правилами).
- `extracted_fields` опционален (если передан — объединяется с regex-извлечением).

### GET `/tasks/{id}`
Возвращает:
- задачу,
- версии сообщений,
- доставки и статусы.

### POST `/tasks/{id}/dispatch`
Отправляет версии в Telegram по role->chat_id из `.env`.

### GET `/metrics?from=<iso>&to=<iso>`
Возвращает агрегаты по deliveries за период.

---

## 7. Логирование и аудит

- Все секреты только через env.
- Логи в JSON (`stdout`) для API и бота.
- Таблица `audit_log` хранит бизнес-события:
  - `created`
  - `dispatched`
  - `acknowledged`
  - `done`
  - `need_clarification`

---

## 8. Схема БД

### `tasks`
- id, source, task_type, raw_text, priority, meta, extracted_fields, created_at

### `task_versions`
- id, task_id, role, text, created_at

### `deliveries`
- id, task_id, version_id, role, chat_id, message_id, status,
  sent_at, acknowledged_at, done_at, created_at

### `audit_log`
- id, task_id, delivery_id, event_type, payload, created_at

---

## 9. Как добавить новый тип задачи

1. Откройте `services/backend/app/services/generator.py`.
2. Добавьте правило в `TASK_TYPE_RULES`, например:
   ```python
   "maintenance": ["профилактика", "ТО", "обслуживание"]
   ```
3. При необходимости расширьте `extract_fields` новыми regex.
4. Уточните шаблоны `generate_versions` для новой логики.
5. Добавьте unit-тест в `tests/test_generator.py`.

---

## 10. Локальные проверки

```bash
python -m compileall services/backend/app tests
pytest
```

Если в среде нет доступа к индексам пакетов, используйте проверку через Docker (`docker compose up --build`), где зависимости ставятся в контейнере.
