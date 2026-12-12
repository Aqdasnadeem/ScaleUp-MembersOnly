import pytest

from app.schemas import FeedbackRow
from app.topics import TOPIC_LABELS, classify_topic
from app.transform import transform


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The delivery was late.", "Delivery"),
        ("Shipping was delayed and the courier was slow.", "Delivery"),
        ("The price is too expensive.", "Price"),
        ("This product is overpriced.", "Price"),
        ("The product quality is poor and it is broken.", "Quality"),
        ("The material is defective.", "Quality"),
        ("Customer support was helpful.", "Customer Service"),
        ("The staff gave a rude response.", "Customer Service"),
        ("The packaging and box were damaged.", "Packaging"),
        ("The item was not wrapped properly.", "Packaging"),
        ("The battery performance is poor.", "Product"),
        ("I dislike the product design and size.", "Product"),
        ("This is an ordinary comment.", "Other"),
    ],
)
def test_classifies_feedback_into_expected_topic(text, expected):
    assert classify_topic(text) == expected


@pytest.mark.parametrize("text", ["", " ", "\t\r\n"])
def test_rejects_empty_or_whitespace_feedback(text):
    with pytest.raises(ValueError, match="non-empty string"):
        classify_topic(text)


def test_topic_classification_is_case_insensitive():
    assert classify_topic("DELIVERY was LATE") == "Delivery"


def test_topic_tie_uses_defined_topic_order():
    assert classify_topic("The delivery price.") == "Delivery"


def test_classifier_returns_only_supported_labels():
    assert classify_topic("An ordinary comment") in TOPIC_LABELS


def test_feedback_transform_carries_topic_prediction_to_loader():
    feedback = FeedbackRow.model_validate(
        {
            "date": "2026-10-03",
            "review_text": "The delivery was late.",
        },
        context={"date_format": "DD/MM/YYYY"},
    )

    rows, issues, merged = transform("feedback", [(2, feedback)])

    assert rows[0]["topic_label"] == "Delivery"
    assert issues == []
    assert merged == 0
