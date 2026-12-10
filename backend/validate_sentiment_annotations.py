"""Validate a completed, source-aware P2-31 annotation CSV without changing it."""
import argparse
import csv
import sys
from pathlib import Path

EXPECTED_COLUMNS = (
    "sample_id",
    "source_id",
    "review_text",
    "annotator_1",
    "annotator_2",
    "adjudicated_label",
)
ALLOWED_LABELS = {"Positive", "Neutral", "Negative"}
EXPECTED_SAMPLES = 100


def _normalized_text(text: str) -> str:
    return " ".join(text.split()).casefold()


def validate_annotations(csv_path: str | Path) -> list[str]:
    """Return validation errors; never edits, labels, or adjudicates the CSV."""
    path = Path(csv_path)
    errors = []
    records = []
    record_count = 0
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            header = next(reader, None)
            if header != list(EXPECTED_COLUMNS):
                return [
                    "header must be exactly: %s"
                    % ",".join(EXPECTED_COLUMNS)
                ]
            for row in reader:
                record_count += 1
                if len(row) != len(EXPECTED_COLUMNS):
                    errors.append(
                        "CSV record %d has %d fields; expected %d"
                        % (record_count + 1, len(row), len(EXPECTED_COLUMNS))
                    )
                    continue
                records.append((record_count + 1, dict(zip(EXPECTED_COLUMNS, row))))
    except (OSError, UnicodeError, csv.Error) as exc:
        return ["cannot read a well-formed annotation CSV: %s" % exc]

    if record_count != EXPECTED_SAMPLES:
        errors.append(
            "expected exactly %d data rows; found %d"
            % (EXPECTED_SAMPLES, record_count)
        )

    sample_ids = set()
    source_ids = set()
    normalized_texts = set()
    for row_number, row in records:
        sample_id = row["sample_id"].strip()
        source_id = row["source_id"].strip()
        review_text = row["review_text"]
        if not sample_id:
            errors.append("row %d: sample_id is empty" % row_number)
        elif sample_id in sample_ids:
            errors.append("row %d: duplicate sample_id" % row_number)
        sample_ids.add(sample_id)

        if not source_id:
            errors.append("row %d: source_id is empty" % row_number)
        elif source_id in source_ids:
            errors.append("row %d: duplicate source_id" % row_number)
        source_ids.add(source_id)

        if not review_text.strip():
            errors.append("row %d: review_text is empty" % row_number)
        else:
            normalized = _normalized_text(review_text)
            if normalized in normalized_texts:
                errors.append("row %d: duplicate normalized review_text" % row_number)
            normalized_texts.add(normalized)

        for column in ("annotator_1", "annotator_2", "adjudicated_label"):
            label = row[column]
            if label not in ALLOWED_LABELS:
                errors.append(
                    "row %d: %s must be exactly Positive, Neutral, or Negative"
                    % (row_number, column)
                )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotation_csv", type=Path)
    args = parser.parse_args(argv)

    errors = validate_annotations(args.annotation_csv)
    if errors:
        print(
            "Invalid annotation CSV: %d issue(s); no data was modified."
            % len(errors),
            file=sys.stderr,
        )
        for error in errors[:20]:
            print("ERROR: %s" % error, file=sys.stderr)
        if len(errors) > 20:
            print("ERROR: %d additional issue(s) omitted." % (len(errors) - 20), file=sys.stderr)
        return 1

    print("Valid 100-row annotation CSV; no data was modified.")
    print("This check cannot verify annotator independence or human adjudication.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
