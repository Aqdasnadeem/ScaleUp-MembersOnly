import csv

from validate_sentiment_annotations import EXPECTED_COLUMNS, validate_annotations


def valid_rows():
    return [
        [
            str(index),
            "source-%03d" % index,
            "Review text %03d" % index,
            "Positive",
            "Positive",
            "Positive",
        ]
        for index in range(1, 101)
    ]


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(EXPECTED_COLUMNS)
        writer.writerows(rows)


def test_accepts_complete_source_aware_annotation_csv(tmp_path):
    annotation_csv = tmp_path / "complete.csv"
    write_csv(annotation_csv, valid_rows())

    assert validate_annotations(annotation_csv) == []


def test_rejects_missing_annotator_or_adjudicated_label(tmp_path):
    annotation_csv = tmp_path / "incomplete.csv"
    rows = valid_rows()
    rows[0][3] = ""
    rows[1][4] = "unknown"
    rows[2][5] = ""
    write_csv(annotation_csv, rows)

    errors = validate_annotations(annotation_csv)

    assert any("annotator_1" in error for error in errors)
    assert any("annotator_2" in error for error in errors)
    assert any("adjudicated_label" in error for error in errors)


def test_rejects_invalid_nonempty_adjudicated_label(tmp_path):
    annotation_csv = tmp_path / "invalid-adjudication.csv"
    rows = valid_rows()
    rows[0][5] = "Uncertain"
    write_csv(annotation_csv, rows)

    errors = validate_annotations(annotation_csv)

    assert any(
        "adjudicated_label must be exactly Positive, Neutral, or Negative" in error
        for error in errors
    )


def test_rejects_duplicate_ids_and_normalized_reviews(tmp_path):
    annotation_csv = tmp_path / "duplicates.csv"
    rows = valid_rows()
    rows[1][0] = rows[0][0]
    rows[1][2] = "  REVIEW   TEXT 001 "
    write_csv(annotation_csv, rows)

    errors = validate_annotations(annotation_csv)

    assert any("duplicate sample_id" in error for error in errors)
    assert any("duplicate normalized review_text" in error for error in errors)


def test_rejects_empty_source_or_review_text(tmp_path):
    annotation_csv = tmp_path / "empty-fields.csv"
    rows = valid_rows()
    rows[0][1] = ""
    rows[1][2] = " \t "
    write_csv(annotation_csv, rows)

    errors = validate_annotations(annotation_csv)

    assert any("source_id is empty" in error for error in errors)
    assert any("review_text is empty" in error for error in errors)


def test_rejects_wrong_row_count_and_malformed_field_count(tmp_path):
    annotation_csv = tmp_path / "malformed.csv"
    rows = valid_rows()[:-1]
    rows[0] = rows[0][:-1]
    write_csv(annotation_csv, rows)

    errors = validate_annotations(annotation_csv)

    assert any("expected exactly 100 data rows" in error for error in errors)
    assert any("has 5 fields; expected 6" in error for error in errors)


def test_rejects_malformed_csv_quoting(tmp_path):
    annotation_csv = tmp_path / "malformed-quoting.csv"
    annotation_csv.write_text(
        ",".join(EXPECTED_COLUMNS)
        + '\n1,source-001,"unterminated review,Positive,Positive,Positive\n',
        encoding="utf-8",
    )

    errors = validate_annotations(annotation_csv)

    assert any("cannot read a well-formed annotation CSV" in error for error in errors)


def test_does_not_modify_input_csv(tmp_path):
    annotation_csv = tmp_path / "unchanged.csv"
    write_csv(annotation_csv, valid_rows())
    original_contents = annotation_csv.read_bytes()

    assert validate_annotations(annotation_csv) == []
    assert annotation_csv.read_bytes() == original_contents
