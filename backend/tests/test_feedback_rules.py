import datetime as dt

import pytest
from pydantic import ValidationError

from app.pipeline import process_job
from app.schemas import FeedbackRow
from app.transform import transform
from tests.helpers import count, new_job


def feedback(**overrides):
    row = {
        "date": "03/10/2026",
        "review_text": "A useful review",
    }
    row.update(overrides)
    return FeedbackRow.model_validate(row, context={"date_format": "DD/MM/YYYY"})


def feedback_hash(**overrides):
    row = feedback(**overrides)
    transformed, _, _ = transform("feedback", [(2, row)])
    return transformed[0]["hash"]


def test_f1_review_text_is_trimmed_whitespace_normalized_and_control_chars_removed():
    row = feedback(review_text=" \tGreat\x01   product!\n ")

    assert row.review_text == "Great product!"


def test_f1_empty_review_text_is_rejected():
    with pytest.raises(ValidationError):
        feedback(review_text="   ")


def test_f1_review_text_over_10000_characters_is_rejected():
    with pytest.raises(ValidationError):
        feedback(review_text="x" * 10001)


@pytest.mark.parametrize("rating", [1, 2, 3, 4, 5])
def test_f2_valid_integer_ratings_are_accepted(rating):
    assert feedback(rating=str(rating)).rating == rating


def test_f2_integral_decimal_rating_is_accepted():
    assert feedback(rating="3.0").rating == 3


@pytest.mark.parametrize("rating", ["2.5", "0", "6"])
def test_f2_fractional_or_out_of_range_rating_is_rejected(rating):
    with pytest.raises(ValidationError):
        feedback(rating=rating)


def test_f2_blank_rating_becomes_null():
    assert feedback(rating="").rating is None


def test_f3_review_id_is_trimmed_and_blank_id_becomes_null():
    assert feedback(review_id="  R-001 ").review_id == "R-001"
    assert feedback(review_id="   ").review_id is None


def test_f3_review_id_over_100_characters_is_rejected():
    with pytest.raises(ValidationError):
        feedback(review_id="R" * 101)


def test_f4_product_name_is_trimmed_lowercase_and_optional():
    assert feedback(product_name=" Blue Pen ").product_name == "blue pen"
    assert feedback(product_name="   ").product_name is None

def test_f4_customer_key_is_trimmed_and_optional():
    assert feedback(customer_key=" C-001 ").customer_key == "C-001"
    assert feedback(customer_key="   ").customer_key is None

def test_f5_date_uses_configured_day_and_month_order():
    dd_mm = FeedbackRow.model_validate(
        {"date": "03/10/2026", "review_text": "Review"},
        context={"date_format": "DD/MM/YYYY"},
    )
    mm_dd = FeedbackRow.model_validate(
        {"date": "03/10/2026", "review_text": "Review"},
        context={"date_format": "MM/DD/YYYY"},
    )

    assert dd_mm.date == dt.date(2026, 10, 3)
    assert mm_dd.date == dt.date(2026, 3, 10)


@pytest.mark.parametrize("date_format", ["DD/MM/YYYY", "MM/DD/YYYY"])
def test_f5_impossible_date_is_rejected(date_format):
    with pytest.raises(ValidationError):
        FeedbackRow.model_validate(
            {"date": "31/02/2026", "review_text": "Review"},
            context={"date_format": date_format},
        )


def test_f6_same_review_id_has_same_key_even_when_text_differs():
    assert feedback_hash(review_id="R-1", review_text="First") == feedback_hash(
        review_id="R-1", review_text="Different"
    )


def test_f6_different_review_ids_have_different_keys():
    assert feedback_hash(review_id="R-1") != feedback_hash(review_id="R-2")


def test_f6_without_id_same_date_and_cleaned_text_has_same_key():
    assert feedback_hash(review_text=" Great  product ") == feedback_hash(
        review_text="Great product"
    )


def test_f6_different_dates_or_cleaned_text_have_different_keys():
    base = feedback_hash(review_text="Same review")
    assert base != feedback_hash(date="04/10/2026", review_text="Same review")
    assert base != feedback_hash(review_text="Different review")


def test_f6_rating_does_not_change_duplicate_key():
    assert feedback_hash(rating="1") == feedback_hash(rating="5")


def test_f6_reupload_skips_feedback_rows_by_row_hash(conn, biz):
    text = "Date,Review\n03/10/2026,Same review\n"

    first = process_job(conn, new_job(conn, biz, "feedback", text))
    count_after_first_load = count(conn, "feedback", biz)
    second = process_job(conn, new_job(conn, biz, "feedback", text))

    assert first["loaded"] == 1
    assert count_after_first_load == 1
    assert second["loaded"] == 0
    assert second["skipped"] == 1
    assert count(conn, "feedback", biz) == count_after_first_load


def test_feedback_sentiment_is_persisted_for_all_three_classes(conn, biz):
    text = (
        "Date,Review\n"
        "03/10/2026,I absolutely love this product!\n"
        "03/10/2026,It is a product.\n"
        "03/10/2026,I hate this product. It broke immediately.\n"
    )

    result = process_job(conn, new_job(conn, biz, "feedback", text))

    cur = conn.cursor()
    cur.execute("select review_text, sentiment_label from feedback where business_id=%s", (biz,))
    labels = {review: label for review, label in cur.fetchall()}
    assert result["status"] == "completed" and result["loaded"] == 3
    assert labels == {
        "I absolutely love this product!": "Positive",
        "It is a product.": "Neutral",
        "I hate this product. It broke immediately.": "Negative",
    }


def test_feedback_sentiment_is_scoped_to_its_business(conn, biz):
    cur = conn.cursor()
    cur.execute(
        "insert into businesses(business_name,date_format) values('Other sentiment tenant','DD/MM/YYYY') returning business_id"
    )
    other_biz = cur.fetchone()[0]
    conn.commit()
    text = "Date,Review\n03/10/2026,I love this product!\n"

    process_job(conn, new_job(conn, biz, "feedback", text))
    process_job(conn, new_job(conn, other_biz, "feedback", text))

    cur.execute(
        "select business_id, sentiment_label from feedback where business_id=any(%s)",
        ([biz, other_biz],),
    )
    labels_by_business = {business_id: label for business_id, label in cur.fetchall()}
    assert labels_by_business == {biz: "Positive", other_biz: "Positive"}
