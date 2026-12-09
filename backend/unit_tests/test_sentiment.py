import pytest

from app.schemas import FeedbackRow
from app.sentiment import classify_sentiment
from app.transform import transform


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I absolutely love this product!", "Positive"),
        ("It is a product.", "Neutral"),
        ("I hate this product. It broke immediately.", "Negative"),
    ],
)
def test_classifies_positive_neutral_and_negative_feedback(text, expected):
    assert classify_sentiment(text) == expected


@pytest.mark.parametrize("text", ["", " ", "\t\r\n"])
def test_rejects_empty_or_whitespace_feedback(text):
    with pytest.raises(ValueError, match="non-empty string"):
        classify_sentiment(text)


def test_classifier_returns_only_supported_labels():
    assert classify_sentiment("The package arrived.") in {
        "Positive",
        "Neutral",
        "Negative",
    }


def test_feedback_transform_carries_the_prediction_to_the_loader():
    feedback = FeedbackRow.model_validate(
        {"date": "2026-10-03", "review_text": "I love this product!"},
        context={"date_format": "DD/MM/YYYY"},
    )

    rows, issues, merged = transform("feedback", [(2, feedback)])

    assert rows[0]["sentiment_label"] == "Positive"
    assert issues == [] and merged == 0
