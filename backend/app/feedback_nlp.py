"""Rule-based sentiment and topic tagging for customer feedback (no external model)."""
import re

TOPIC_KEYWORDS = {
    "Delivery & shipping": ["deliver", "shipping", "shipped", "courier", "arrived", "arrive", "late", "dispatch", "tracking"],
    "Product quality": ["quality", "broken", "damaged", "defect", "faulty", "durable", "cheap", "material", "stitch", "fell apart"],
    "Price & value": ["price", "pricey", "expensive", "cheap", "value", "worth", "overpriced", "afford", "discount", "cost"],
    "Customer service": ["service", "support", "staff", "refund", "return", "rude", "helpful", "response", "replace"],
    "Packaging": ["packag", "box", "wrapped", "wrapping", "sealed"],
    "Size & fit": ["size", "fit", "fitting", "small", "large", "tight", "loose"],
    "Taste & freshness": ["taste", "tasty", "flavor", "flavour", "fresh", "stale", "delicious", "expired"],
}
OTHER_TOPIC = "Other"

POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "love", "loved", "perfect", "best", "happy", "satisfied",
    "fast", "nice", "awesome", "recommend", "wonderful", "fantastic", "helpful", "worth", "fresh", "delicious",
}
NEGATIVE_WORDS = {
    "bad", "poor", "terrible", "awful", "worst", "hate", "disappointed", "disappointing", "broken", "damaged",
    "late", "slow", "rude", "waste", "refund", "faulty", "defective", "expensive", "overpriced", "stale", "never",
}

_TOPIC_PATTERNS = {
    topic: re.compile(r"\b(?:" + "|".join(re.escape(k) for k in words) + ")", re.IGNORECASE)
    for topic, words in TOPIC_KEYWORDS.items()
}
_WORD = re.compile(r"[a-z']+")


def classify_sentiment(rating, text: str) -> str:
    """Rating wins when present (4-5 positive, 3 neutral, 1-2 negative); otherwise word counts."""
    if rating is not None:
        return "positive" if rating >= 4 else "neutral" if rating == 3 else "negative"
    words = _WORD.findall((text or "").lower())
    score = sum(w in POSITIVE_WORDS for w in words) - sum(w in NEGATIVE_WORDS for w in words)
    return "positive" if score > 0 else "negative" if score < 0 else "neutral"


def extract_topics(text: str) -> list[str]:
    found = [topic for topic, pattern in _TOPIC_PATTERNS.items() if pattern.search(text or "")]
    return found or [OTHER_TOPIC]
