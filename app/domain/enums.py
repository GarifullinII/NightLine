from enum import Enum


class RequestStatus(str, Enum):
    NEW_AFTER_HOURS = "new_after_hours"
    NEW_BUSINESS_HOURS = "new_business_hours"


class DealCategory(str, Enum):
    PURCHASE = "purchase"
    SALE = "sale"
    RENT = "rent"
    MORTGAGE = "mortgage"
    LEGAL_CHECK = "legal_check"
    DEAL_SUPPORT = "deal_support"


class Priority(str, Enum):
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class RoutingSla(str, Enum):
    URGENT_CALLBACK = "urgent_callback"
    EARLY_MORNING_CALLBACK = "early_morning_callback"
    NEXT_BUSINESS_MORNING = "next_business_morning"


class RoutingReason(str, Enum):
    AFTER_HOURS = "after_hours_voice_intake"
    BUSINESS_HOURS = "business_hours_voice_intake"


class InputMode(str, Enum):
    VOICE = "voice"
    TEXT = "text"

