from __future__ import annotations

FIELD_LABELS = {
    "request_summary": "Суть обращения",
    "client_name": "Имя клиента",
    "phone": "Телефон",
    "deal_type": "Тип сделки",
    "property_location": "Объект или район",
    "urgency": "Срочность",
    "preferred_contact_time": "Удобное время связи",
}

CONFIRMATION_LABELS = {
    "request_summary": "суть",
    "client_name": "имя",
    "phone": "телефон",
    "deal_type": "тип сделки",
    "property_location": "объект/район",
    "urgency": "срочность",
    "preferred_contact_time": "время связи",
}

REQUIRED_FIELDS = [
    "request_summary",
    "deal_type",
    "property_location",
    "urgency",
    "client_name",
    "phone",
    "preferred_contact_time",
]

UNCERTAIN_LOCATION_ANSWERS = {
    "не знаю",
    "незнаю",
    "не помню",
    "без понятия",
    "не уверен",
    "не уверена",
    "затрудняюсь",
    "пока не знаю",
}

