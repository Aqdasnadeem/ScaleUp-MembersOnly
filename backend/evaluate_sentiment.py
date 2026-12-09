"""Evaluate VADER predictions against adjudicated feedback annotations."""
import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from app.sentiment import SentimentLabel, classify_sentiment

LABELS: tuple[SentimentLabel, ...] = ("Positive", "Neutral", "Negative")
DEFAULT_ANNOTATION_CSV = (
    Path(__file__).parent / "docs" / "sentiment-annotation-template.csv"
)


class NoEligibleSamplesError(ValueError):
    """Raised when an annotation file contains no usable labelled feedback."""


@dataclass(frozen=True)
class EvaluationResult:
    evaluated_samples: int
    skipped_rows: int
    actual_counts: dict[SentimentLabel, int]
    predicted_counts: dict[SentimentLabel, int]
    confusion_matrix: tuple[tuple[int, ...], ...]
    accuracy: float
    macro_precision: float
    macro_recall: float
    macro_f1: float


def _metrics(
    actual: list[SentimentLabel],
    predicted: list[SentimentLabel],
    skipped_rows: int,
) -> EvaluationResult:
    counts = {label: 0 for label in LABELS}
    predicted_counts = {label: 0 for label in LABELS}
    matrix = [[0 for _ in LABELS] for _ in LABELS]
    label_indexes = {label: index for index, label in enumerate(LABELS)}

    for actual_label, predicted_label in zip(actual, predicted):
        counts[actual_label] += 1
        predicted_counts[predicted_label] += 1
        matrix[label_indexes[actual_label]][label_indexes[predicted_label]] += 1

    per_class_precision = []
    per_class_recall = []
    per_class_f1 = []
    for index in range(len(LABELS)):
        true_positive = matrix[index][index]
        false_positive = sum(matrix[row][index] for row in range(len(LABELS))) - true_positive
        false_negative = sum(matrix[index]) - true_positive
        precision = (
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive
            else 0.0
        )
        recall = (
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative
            else 0.0
        )
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )
        per_class_precision.append(precision)
        per_class_recall.append(recall)
        per_class_f1.append(f1)

    sample_count = len(actual)
    correct = sum(matrix[index][index] for index in range(len(LABELS)))
    return EvaluationResult(
        evaluated_samples=sample_count,
        skipped_rows=skipped_rows,
        actual_counts=counts,
        predicted_counts=predicted_counts,
        confusion_matrix=tuple(tuple(row) for row in matrix),
        accuracy=correct / sample_count,
        macro_precision=sum(per_class_precision) / len(LABELS),
        macro_recall=sum(per_class_recall) / len(LABELS),
        macro_f1=sum(per_class_f1) / len(LABELS),
    )


def evaluate_annotations(csv_path: str | Path) -> EvaluationResult:
    """Read adjudicated rows and evaluate them without modifying the source CSV."""
    actual: list[SentimentLabel] = []
    predicted: list[SentimentLabel] = []
    skipped_rows = 0
    required_columns = {"review_text", "adjudicated_label"}

    with Path(csv_path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise NoEligibleSamplesError("annotation CSV is empty or has no header")

        headers = [header.strip() if header else "" for header in reader.fieldnames]
        if len(headers) != len(set(headers)):
            raise ValueError("annotation CSV contains duplicate column names")
        reader.fieldnames = headers
        missing_columns = required_columns.difference(headers)
        if missing_columns:
            raise ValueError(
                "annotation CSV is missing required column(s): "
                + ", ".join(sorted(missing_columns))
            )

        for row_number, row in enumerate(reader, start=2):
            text_value = row.get("review_text")
            label_value = row.get("adjudicated_label")
            review_text = text_value.strip() if isinstance(text_value, str) else ""
            label_text = label_value.strip() if isinstance(label_value, str) else ""

            if label_text and label_text not in LABELS:
                raise ValueError(
                    "invalid adjudicated_label on CSV row %d: %r; expected one of %s"
                    % (row_number, label_text, ", ".join(LABELS))
                )
            if not review_text or not label_text:
                skipped_rows += 1
                continue

            label = label_text
            actual.append(label)
            predicted.append(classify_sentiment(review_text))

    if not actual:
        raise NoEligibleSamplesError(
            "no eligible samples: each evaluated row needs non-empty review_text "
            "and adjudicated_label"
        )

    return _metrics(actual, predicted, skipped_rows)


def _print_result(result: EvaluationResult, output: TextIO) -> None:
    print("Evaluated samples: %d" % result.evaluated_samples, file=output)
    print("Skipped incomplete rows: %d" % result.skipped_rows, file=output)
    print("Adjudicated class counts:", file=output)
    for label in LABELS:
        print("  %s: %d" % (label, result.actual_counts[label]), file=output)
    print("Predicted class counts:", file=output)
    for label in LABELS:
        print("  %s: %d" % (label, result.predicted_counts[label]), file=output)

    print(
        "Confusion matrix (rows=adjudicated, columns=predicted; order=%s):"
        % ", ".join(LABELS),
        file=output,
    )
    for label, row in zip(LABELS, result.confusion_matrix):
        print("  %s: %s" % (label, ", ".join(str(value) for value in row)), file=output)

    print("Accuracy: %.4f" % result.accuracy, file=output)
    print("Macro precision: %.4f" % result.macro_precision, file=output)
    print("Macro recall: %.4f" % result.macro_recall, file=output)
    print("Macro-F1: %.4f" % result.macro_f1, file=output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "annotation_csv",
        nargs="?",
        type=Path,
        default=DEFAULT_ANNOTATION_CSV,
        help="annotation CSV (default: the checked-in 100-row template)",
    )
    args = parser.parse_args(argv)

    try:
        result = evaluate_annotations(args.annotation_csv)
    except NoEligibleSamplesError as exc:
        print(
            "WARNING: 0 valid adjudicated samples; fewer than 100 are available.",
            file=sys.stderr,
        )
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1
    except (OSError, csv.Error, ValueError) as exc:
        print("ERROR: sentiment evaluation failed: %s" % exc, file=sys.stderr)
        return 1

    if result.evaluated_samples < 100:
        print(
            "WARNING: only %d valid adjudicated samples; 100 are required "
            "for the planned evaluation." % result.evaluated_samples,
            file=sys.stderr,
        )
    _print_result(result, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
