# NightLine

MVP голосового бота для нерабочего времени: принимает обращение клиента по недвижимости, задает уточняющие вопросы, фиксирует суть запроса и сохраняет структурированную заявку.

## Что внутри

- Web-интерфейс с голосовым вводом в браузере через Web Speech API.
- Python backend на FastAPI.
- Сценарий диалога для обращений по сделкам с недвижимостью.
- Локальная логика извлечения полей, чтобы прототип работал без API-ключей.
- Опциональная LLM-интеграция: OpenAI, DeepSeek или OpenRouter.
- Сохранение результата в `data/requests.jsonl`.
- Защищенное чтение сохраненных заявок через `ADMIN_TOKEN`.
- Рабочая интеграция: HTTP webhook в CRM или локальная outbox-очередь.
- Краткая flow-схема: `docs/flow.mmd`.

## Структура проекта

Код разложен по слоям, чтобы расширять сценарии без разрастания HTTP-слоя или CRM-адаптера:

```text
app/domain/       модели заявки, перечисления, валидаторы, расписание и правила приоритета
app/application/  сценарий диалога, состояние сессии, privacy и guardrails
app/extractors/   имя, телефон, время, локация, тип сделки и срочность
app/ports/        протоколы хранилища, LLM и CRM
app/adapters/     JSONL storage, CRM webhook, OpenAI/DeepSeek/OpenRouter
app/workers/      фоновая повторная доставка outbox
app/api/          FastAPI routes и HTTP request/response schemas
tests/            табличные тесты фраз и интеграционные тесты полного flow
```

## Запуск локально

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Откройте: http://127.0.0.1:8000

Для голосового ввода лучше использовать Chrome или Edge. Если браузер не поддерживает распознавание речи, можно проверить тот же flow через текстовое поле.

## Доступ к сохраненным заявкам

Файл заявок содержит персональные данные, поэтому эндпоинт `GET /api/requests` закрыт админским токеном. Задайте сильный `ADMIN_TOKEN` в `.env`, затем передавайте его в заголовке:

```bash
curl -H "Authorization: Bearer change-me-local-token" http://127.0.0.1:8000/api/requests
```

Без `ADMIN_TOKEN` админский эндпоинт отключен. На Unix/macOS каталог `data` ограничивается правами `700`, файл `data/requests.jsonl` - правами `600`.

## Защитные лимиты

Активные диалоговые сессии хранятся в памяти, поэтому backend ограничивает их срок жизни и количество:

```env
SESSION_TTL_SECONDS=7200
MAX_ACTIVE_SESSIONS=500
MAX_MESSAGE_LENGTH=2000
LLM_ALLOW_PII=false
```

Сообщения длиннее `MAX_MESSAGE_LENGTH` отклоняются, а старые или лишние сессии удаляются из памяти.

По умолчанию внешней LLM не передаются телефон и имя клиента: `LLM_ALLOW_PII=false`. В prompt уходят очищенные поля и текст с маскированными телефонами. Если клиент дал отдельное согласие и это нужно для теста интеграции, можно явно включить:

```env
LLM_ALLOW_PII=true
```

## Расписание компании

Стартовая реплика и метки заявки зависят от расписания компании. По умолчанию используется часовой пояс Нижнего Новгорода и окно 09:00-20:00:

```env
COMPANY_TIMEZONE=Europe/Moscow
BUSINESS_HOURS_START=09:00
BUSINESS_HOURS_END=20:00
BUSINESS_WORKING_DAYS=1,2,3,4,5,6,7
BUSINESS_HOLIDAYS=
```

`BUSINESS_WORKING_DAYS` задается ISO-номерами дней недели: `1` - понедельник, `7` - воскресенье. Праздники перечисляются датами через запятую, например:

```env
BUSINESS_HOLIDAYS=2026-01-01,2026-01-07,2026-05-09
```

Текущий расчет можно проверить через `GET /health`: в ответе есть блок `business_hours`.

Проверить события доставки можно так:

```bash
curl -H "Authorization: Bearer change-me-local-token" http://127.0.0.1:8000/api/integration-events
```

## CRM-интеграция

Если `CRM_WEBHOOK_URL` не задан, бот не теряет заявку: payload сохраняется в локальную очередь `data/integration_outbox.jsonl` со статусом `queued_local`.

Для реальной HTTP-доставки задайте:

```env
CRM_WEBHOOK_URL=https://example-crm.local/webhook
CRM_API_TOKEN=...
CRM_RETRY_ATTEMPTS=3
CRM_TIMEOUT_SECONDS=5
```

При сохранении заявки backend отправляет `integration_payload` в CRM через `POST`, добавляет заголовок `Idempotency-Key`, повторяет запрос при ошибке и пишет результат доставки в `integration_delivery` внутри заявки и в outbox.

Заявка сначала сохраняется локально в `data/requests.jsonl`, и только после этого выполняется CRM-доставка. Если процесс упал между локальным сохранением и отправкой, фоновый обработчик найдет заявку без события `delivered` и повторит доставку.

Настройки повторной доставки:

```env
CRM_OUTBOX_RETRY_ENABLED=true
CRM_OUTBOX_RETRY_INTERVAL_SECONDS=60
CRM_OUTBOX_RETRY_BATCH_SIZE=100
```

Повторная доставка использует тот же `Idempotency-Key`, поэтому CRM должна обрабатывать повторные запросы идемпотентно.

## Хранение сессий

Диалоговые сессии сохраняются в `data/sessions/*.json` и защищаются файловыми lock-файлами. Это позволяет восстановить незавершенную сессию после перезапуска backend и снижает риск конфликтов при нескольких workers на одной машине и общем `DATA_DIR`.

Для нескольких серверов или контейнеров с разными файловыми системами нужен внешний session store, например Redis или база данных.

## Подключение LLM

По умолчанию используется локальная логика:

```env
LLM_PROVIDER=local
```

OpenAI:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o-mini
```

DeepSeek:

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=...
DEEPSEEK_MODEL=deepseek-chat
```

OpenRouter:

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=...
OPENROUTER_MODEL=openai/gpt-4o-mini
```

## Проверка flow

Пример первого сообщения клиента:

```text
Мы завтра хотим внести аванс за квартиру в Самаре, но есть сомнения по документам.
```

Бот уточнит недостающие поля: объект, срочность, имя, телефон, удобное время связи. После заполнения всех обязательных полей появится итоговая JSON-карточка, а запись сохранится в `data/requests.jsonl`.

## Пример JSON-ответа

Когда диалог завершен, `POST /api/message` возвращает ответ с `completed: true` и заполненным `request_record`:

```json
{
  "session_id": "b7c1f0f5d6a94b1c9b8c0b8d0f2c3a11",
  "assistant_reply": "Спасибо, обращение зафиксировано. Приоритет заявки: высокий. Я сохранил суть запроса, контакты и передам обращение специалисту.",
  "completed": true,
  "state": {
    "status": "completed",
    "fields": {
      "request_summary": "Хотим внести аванс за квартиру, есть сомнения по документам.",
      "deal_type": "покупка",
      "property_location": "Самара, квартира на улице Гагарина",
      "urgency": "высокая: нужен контакт ранним утром",
      "client_name": "Иван",
      "phone": "+79001234567",
      "preferred_contact_time": "утром"
    },
    "missing_fields": [],
    "last_question_field": null,
    "saved_record_id": "NL-20260714-A1B2C3",
    "priority": "high",
    "priority_label": "Высокий",
    "off_topic_count": 0,
    "off_topic_messages": [],
    "llm_provider": "local",
    "llm_enabled": false,
    "llm_allows_pii": false,
    "llm_error": null,
    "business_hours": {
      "is_open": true,
      "reason": "open",
      "local_time": "2026-07-14T10:30:00+03:00",
      "timezone": "Europe/Moscow",
      "open_time": "09:00",
      "close_time": "20:00",
      "working_days": [1, 2, 3, 4, 5, 6, 7],
      "holidays": []
    }
  },
  "request_record": {
    "id": "NL-20260714-A1B2C3",
    "created_at": "2026-07-14T07:30:00+00:00",
    "status": "new_business_hours",
    "source": "web_voice",
    "summary": "Хотим внести аванс за квартиру, есть сомнения по документам.",
    "category": "purchase",
    "priority": "high",
    "fields": {
      "request_summary": "Хотим внести аванс за квартиру, есть сомнения по документам.",
      "deal_type": "покупка",
      "property_location": "Самара, квартира на улице Гагарина",
      "urgency": "высокая: нужен контакт ранним утром",
      "client_name": "Иван",
      "phone": "+79001234567",
      "preferred_contact_time": "утром"
    },
    "routing": {
      "team": "real_estate_support",
      "sla": "early_morning_callback",
      "reason": "business_hours_voice_intake"
    },
    "integration_payload": {
      "crm_lead": {
        "external_id": "NL-20260714-A1B2C3",
        "title": "Ночное обращение: purchase",
        "client_name": "Иван",
        "phone": "+79001234567",
        "comment": "Хотим внести аванс за квартиру, есть сомнения по документам.",
        "tags": ["business-hours", "voice-bot", "purchase"],
        "priority": "high"
      },
      "notification": {
        "channel": "manager_queue",
        "text": "NL-20260714-A1B2C3: Хотим внести аванс за квартиру, есть сомнения по документам."
      }
    },
    "dialog": [
      {
        "role": "assistant",
        "content": "Добрый день. Сейчас рабочее время, я зафиксирую обращение и передам его специалисту по недвижимости."
      },
      {
        "role": "user",
        "content": "Мы завтра хотим внести аванс за квартиру в Самаре, но есть сомнения по документам."
      }
    ],
    "integration_delivery": {
      "status": "queued_local",
      "attempts": 0,
      "target": "local_outbox",
      "response_status": null,
      "error": "CRM_WEBHOOK_URL is not configured"
    }
  }
}
```

## Схема для Miro

Файл `docs/flow.mmd` содержит короткую Mermaid-схему:

```mermaid
flowchart LR
    subgraph input["Вход"]
        client["Голос или текст клиента"] --> speech["Web Speech API"]
    end
    subgraph processing["Обработка"]
        api["FastAPI: session и message"] --> dialog["Сценарий диалога и состояние"]
        dialog --> extract["Extractors: имя, телефон, время, локация, сделка"]
        extract --> enough{"Все обязательные поля заполнены?"}
        enough -->|"нет"| clarify["Уточняющий вопрос"]
        clarify --> dialog
        enough -->|"да"| record["RequestRecord: заявка, приоритет, маршрутизация"]
    end
    subgraph output["Выход"]
        storage["JSONL: заявка и сессия"] --> outbox["Outbox и CRM webhook"]
        outbox --> manager["Очередь менеджера"]
    end
    speech --> api
    record --> storage
```
