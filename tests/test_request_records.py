from __future__ import annotations

import unittest

from pydantic import ValidationError

from app.domain.models import RequestRecord
from app.domain.request_records import build_request_record, categorize, prioritize, routing_sla


class RequestRecordsTest(unittest.TestCase):
    def test_build_request_record_creates_crm_payload(self) -> None:
        fields = {
            "request_summary": "Хотим внести аванс за квартиру, есть сомнения по документам.",
            "deal_type": "покупка",
            "property_location": "Самара",
            "urgency": "утром",
            "client_name": "Иван",
            "phone": "+79001234567",
            "preferred_contact_time": "утром",
        }
        dialog = [{"role": "user", "content": "Нужна помощь с покупкой"}]

        record = build_request_record(fields=fields, dialog=dialog, input_mode="voice")

        self.assertTrue(record["id"].startswith("NL-"))
        self.assertEqual(record["source"], "web_voice")
        self.assertEqual(record["category"], "purchase")
        self.assertEqual(record["priority"], "high")
        self.assertEqual(record["status"], "new_after_hours")
        self.assertEqual(record["routing"]["sla"], "early_morning_callback")
        self.assertEqual(record["routing"]["reason"], "after_hours_voice_intake")
        self.assertEqual(record["integration_payload"]["crm_lead"]["external_id"], record["id"])
        self.assertEqual(record["integration_payload"]["crm_lead"]["client_name"], "Иван")
        self.assertEqual(record["integration_payload"]["crm_lead"]["tags"][0], "after-hours")
        self.assertEqual(record["integration_payload"]["notification"]["channel"], "manager_queue")
        self.assertEqual(record["fields"], fields)
        self.assertEqual(record["dialog"], dialog)
        self.assertEqual(RequestRecord.model_validate(record).id, record["id"])

    def test_build_request_record_marks_business_hours_intake(self) -> None:
        fields = {
            "request_summary": "Нужна консультация по покупке",
            "deal_type": "покупка",
        }

        record = build_request_record(
            fields=fields,
            dialog=[],
            input_mode="text",
            is_business_hours=True,
        )

        self.assertEqual(record["status"], "new_business_hours")
        self.assertEqual(record["routing"]["reason"], "business_hours_voice_intake")
        self.assertEqual(record["integration_payload"]["crm_lead"]["tags"][0], "business-hours")

    def test_request_record_schema_rejects_invalid_category_and_extra_fields(self) -> None:
        record = build_request_record(
            fields={"request_summary": "Нужна консультация", "deal_type": "покупка"},
            dialog=[],
            input_mode="text",
        )
        record["category"] = "unknown"
        record["unexpected"] = True

        with self.assertRaises(ValidationError):
            RequestRecord.model_validate(record)

    def test_classification_defaults_to_deal_support_and_normal_priority(self) -> None:
        fields = {
            "request_summary": "Нужна консультация по сделке",
            "deal_type": "сопровождение сделки",
        }

        self.assertEqual(categorize(fields), "deal_support")
        self.assertEqual(prioritize(fields), "normal")
        self.assertEqual(routing_sla("normal"), "next_business_morning")


if __name__ == "__main__":
    unittest.main()
