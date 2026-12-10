import csv
import io
from unittest.mock import Mock

from app.loader import bulk_load
from app.schemas import FeedbackRow
from app.transform import transform


def test_sentiment_labels_reach_feedback_insert_without_database():
    cases = [
        ("I absolutely love this product!", "Positive"),
        ("It is a product.", "Neutral"),
        ("I hate this product. It broke immediately.", "Negative"),
    ]
    good = [
        (
            row_number,
            FeedbackRow.model_validate(
                {"date": "2026-10-03", "review_text": text},
                context={"date_format": "DD/MM/YYYY"},
            ),
        )
        for row_number, (text, _) in enumerate(cases, start=2)
    ]

    rows, issues, merged = transform("feedback", good)
    cursor = Mock()
    cursor.rowcount = len(rows)
    staged_csv = []
    cursor.copy_expert.side_effect = lambda _sql, stream: staged_csv.append(stream.read())

    loaded = bulk_load(cursor, "business-id", "job-id", "feedback", rows)

    assert issues == []
    assert merged == 0
    assert loaded == len(cases)
    staged_rows = list(csv.reader(io.StringIO(staged_csv[0])))
    assert [row[-1] for row in staged_rows] == [label for _, label in cases]

    staging_sql = cursor.execute.call_args_list[0].args[0]
    insert_sql = cursor.execute.call_args_list[-1].args[0]
    assert "sentiment_label text" in staging_sql
    insert_columns = insert_sql.partition("select")[0]
    assert "sentiment_label" in insert_columns
    assert "s.sentiment_label from stg s" in insert_sql
