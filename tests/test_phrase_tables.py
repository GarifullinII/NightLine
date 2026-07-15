from __future__ import annotations

import unittest

from app.extractors.deal import extract_deal_type
from app.extractors.location import extract_location
from app.extractors.name import extract_name
from app.extractors.phone import extract_phone
from app.extractors.time import extract_contact_time
from app.extractors.urgency import extract_urgency


class PhraseTableTest(unittest.TestCase):
    def test_extractors_cover_representative_voice_phrases(self) -> None:
        cases = [
            ("name", extract_name, "меня зовут Елена", "Елена"),
            ("name", extract_name, "Зови меня Николай", "Николай"),
            ("name", extract_name, "запишите, пожалуйста, Максим", "Максим"),
            ("phone", extract_phone, "8 900 123 45 67", "+79001234567"),
            ("phone", extract_phone, "+7 (999) 111-22-33", "+79991112233"),
            ("time", extract_contact_time, "с 9 до 11", "с 09:00 до 11:00"),
            ("time", extract_contact_time, "я бы хотел связаться сейчас", "сейчас"),
            ("time", extract_contact_time, "ближе к вечеру", "ближе к вечеру"),
            ("urgency", extract_urgency, "я бы хотел связаться сейчас", "срочная: нужен контакт как можно скорее"),
            ("location", extract_location, "в Самаре", "в Самаре"),
            ("location", extract_location, "где-то под самарой", "под самарой"),
            ("location", extract_location, "по адресу Нижний Новгород, улица Ильинская", "по адресу Нижний Новгород, улица Ильинская"),
            ("deal", extract_deal_type, "хочу арендовать квартиру", "аренда"),
            ("deal", extract_deal_type, "нужно проверить документы", "проверка документов"),
        ]
        for label, extractor, phrase, expected in cases:
            with self.subTest(field=label, phrase=phrase):
                self.assertEqual(extractor(phrase.lower() if label in {"time", "deal", "urgency"} else phrase), expected)

    def test_uncertain_or_invalid_phrases_are_rejected(self) -> None:
        self.assertIsNone(extract_location("не знаю", allow_bare=True))
        self.assertIsNone(extract_phone("12345"))
        self.assertIsNone(extract_contact_time("в 27:90"))
        self.assertIsNone(extract_name("Привет, я бы хотел купить квартиру в Самаре", allow_bare_lowercase=False))
        self.assertIsNone(extract_name("Я хочу купить квартиру в Самаре", allow_bare_lowercase=False))
        self.assertIsNone(extract_name("Как можно страшнее", allow_bare_lowercase=False))

    def test_name_can_still_be_introduced_with_pronoun(self) -> None:
        self.assertEqual(extract_name("Я Алексей, хочу купить квартиру", allow_bare_lowercase=False), "Алексей")
        self.assertEqual(
            extract_name("можно Максим", allow_bare_lowercase=True, allow_preference_phrases=True),
            "Максим",
        )


if __name__ == "__main__":
    unittest.main()
