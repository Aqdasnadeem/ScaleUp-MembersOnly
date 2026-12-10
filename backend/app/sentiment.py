"""English feedback sentiment classification using VADER's compound score."""
from functools import lru_cache
from typing import Literal

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

SentimentLabel = Literal["Positive", "Neutral", "Negative"]


@lru_cache(maxsize=1)
def _analyzer() -> SentimentIntensityAnalyzer:
    return SentimentIntensityAnalyzer()


def classify_sentiment(text: str) -> SentimentLabel:
    """Classify non-empty text with VADER's standard compound-score thresholds."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("feedback text must be a non-empty string")

    compound = _analyzer().polarity_scores(text)["compound"]
    if compound >= 0.05:
        return "Positive"
    if compound <= -0.05:
        return "Negative"
    return "Neutral"
