"""P2-32: deterministic feedback topic classification."""

import re

TOPIC_KEYWORDS = {
    "Delivery": (
        "delivery", "shipping", "shipped", "courier", "late", "delayed",
        "delay", "arrived", "arrival", "tracking", "shipment", "dispatch",
    ),
    "Price": (
        "price", "cost", "expensive", "cheap", "affordable", "discount",
        "overpriced", "refund", "value",
    ),
    "Quality": (
        "quality", "broken", "defect", "defective", "faulty", "durability",
        "durable", "material", "damaged", "poor",
    ),
    "Customer Service": (
        "support", "service", "staff", "agent", "representative", "response",
        "responded", "helpful", "rude", "complaint", "communication",
    ),
    "Packaging": (
        "packaging", "box", "wrapped", "wrapping", "unwrapped",
    ),
    "Product": (
        "feature", "design", "size", "color", "colour", "battery",
        "performance", "functionality", "interface",
    ),
}

TOPIC_LABELS = tuple(TOPIC_KEYWORDS) + ("Other",)
UNCLASSIFIED_LABEL = "Unclassified"


def classify_topic(text: str) -> str:
    """Classify feedback using keyword matches; ties follow topic order."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("feedback text must be a non-empty string")

    normalized = text.casefold()
    best_label = "Other"
    best_score = 0

    for label, keywords in TOPIC_KEYWORDS.items():
        score = sum(
            len(re.findall(
                r"(?<![a-z0-9_])" + re.escape(word) + r"(?![a-z0-9_])",
                normalized,
            ))
            for word in keywords
        )
        if score > best_score:
            best_label = label
            best_score = score

    return best_label
