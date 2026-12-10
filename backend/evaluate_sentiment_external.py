"""Build and evaluate a separate binary UCI sentiment benchmark with production inference."""
import argparse
import csv
import random
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from app.sentiment import SentimentLabel, classify_sentiment

RANDOM_SEED = 31026
SAMPLES_PER_CLASS = 50
BINARY_LABELS = ("Positive", "Negative")
PREDICTION_LABELS = ("Positive", "Negative", "Neutral")
CSV_COLUMNS = (
    "sample_id",
    "review_text",
    "reference_label",
    "source_file",
    "source_dataset",
)
SOURCE_FILES = (
    ("amazon_cells_labelled.txt", "Amazon"),
    ("imdb_labelled.txt", "IMDb"),
    ("yelp_labelled.txt", "Yelp"),
)
SOURCE_CATEGORIES = dict(SOURCE_FILES)
DEFAULT_BENCHMARK_CSV = (
    Path(__file__).parent / "docs" / "sentiment-uci-external-benchmark-100.csv"
)


@dataclass(frozen=True)
class SourceSample:
    review_text: str
    reference_label: str
    source_file: str
    source_dataset: str


@dataclass(frozen=True)
class BenchmarkSample:
    sample_id: str
    review_text: str
    reference_label: str
    source_file: str
    source_dataset: str


@dataclass(frozen=True)
class ClassMetrics:
    support: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class EvaluationResult:
    evaluated_samples: int
    actual_counts: dict[str, int]
    predicted_counts: dict[str, int]
    confusion_matrix: tuple[tuple[int, ...], ...]
    accuracy: float
    per_class: dict[str, ClassMetrics]
    macro_precision: float
    macro_recall: float
    macro_f1: float


def normalize_text(text: str) -> str:
    """Normalize only for duplicate detection; keep source text unchanged."""
    return " ".join(text.split()).casefold()


def read_uci_sources(root: str | Path) -> list[SourceSample]:
    """Read the three tab-separated UCI files and validate every row."""
    root_path = Path(root)
    if not root_path.is_dir():
        raise ValueError("UCI source directory does not exist: %s" % root_path)

    samples = []
    for filename, category in SOURCE_FILES:
        matches = sorted(root_path.rglob(filename))
        if len(matches) != 1:
            raise ValueError(
                "expected exactly one %s under %s; found %d"
                % (filename, root_path, len(matches))
            )
        path = matches[0]
        with path.open(encoding="utf-8-sig", newline="") as source:
            for line_number, line in enumerate(source, start=1):
                fields = line.rstrip("\r\n").split("\t")
                if len(fields) != 2:
                    raise ValueError(
                        "%s:%d: expected sentence and binary label separated by one tab"
                        % (path, line_number)
                    )
                text, raw_label = fields
                if not text.strip():
                    raise ValueError("%s:%d: sentence is empty" % (path, line_number))
                if raw_label not in {"0", "1"}:
                    raise ValueError(
                        "%s:%d: expected label 0 or 1" % (path, line_number)
                    )
                samples.append(
                    SourceSample(
                        review_text=text,
                        reference_label="Positive" if raw_label == "1" else "Negative",
                        source_file=filename,
                        source_dataset=category,
                    )
                )
    return samples


def select_benchmark_samples(
    source_samples: list[SourceSample],
    seed: int = RANDOM_SEED,
) -> list[BenchmarkSample]:
    """Deduplicate normalized text and select an equal, reproducible class sample."""
    unique_by_text: dict[str, SourceSample] = {}
    for sample in source_samples:
        normalized = normalize_text(sample.review_text)
        if not normalized:
            raise ValueError("source sample contains empty review text")
        existing = unique_by_text.get(normalized)
        if existing is not None:
            if existing.reference_label != sample.reference_label:
                raise ValueError("normalized duplicate text has conflicting labels")
            continue
        unique_by_text[normalized] = sample

    candidates = {
        label: [
            sample
            for sample in unique_by_text.values()
            if sample.reference_label == label
        ]
        for label in BINARY_LABELS
    }
    for label in BINARY_LABELS:
        if len(candidates[label]) < SAMPLES_PER_CLASS:
            raise ValueError(
                "only %d unique %s samples are available; %d required"
                % (len(candidates[label]), label, SAMPLES_PER_CLASS)
            )

    rng = random.Random(seed)
    selected = []
    for label in BINARY_LABELS:
        selected.extend(rng.sample(candidates[label], SAMPLES_PER_CLASS))
    rng.shuffle(selected)

    return [
        BenchmarkSample(
            sample_id=str(index),
            review_text=sample.review_text,
            reference_label=sample.reference_label,
            source_file=sample.source_file,
            source_dataset=sample.source_dataset,
        )
        for index, sample in enumerate(selected, start=1)
    ]


def build_benchmark_samples(
    source_root: str | Path,
    seed: int = RANDOM_SEED,
) -> list[BenchmarkSample]:
    return select_benchmark_samples(read_uci_sources(source_root), seed)


def write_benchmark_csv(
    samples: list[BenchmarkSample],
    output_path: str | Path,
) -> None:
    """Write a new benchmark CSV, refusing to overwrite an existing file."""
    path = Path(output_path)
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for sample in samples:
            writer.writerow(
                {
                    "sample_id": sample.sample_id,
                    "review_text": sample.review_text,
                    "reference_label": sample.reference_label,
                    "source_file": sample.source_file,
                    "source_dataset": sample.source_dataset,
                }
            )


def load_benchmark_csv(csv_path: str | Path) -> list[BenchmarkSample]:
    """Load and strictly validate the fixed 100-row benchmark CSV."""
    samples = []
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(CSV_COLUMNS):
            raise ValueError("benchmark CSV columns do not match the required format")
        for index, row in enumerate(reader, start=1):
            sample_id = row.get("sample_id") or ""
            text = row.get("review_text") or ""
            label = row.get("reference_label") or ""
            source_file = row.get("source_file") or ""
            category = row.get("source_dataset") or ""
            if sample_id != str(index):
                raise ValueError("sample_id values must be sequential from 1")
            if not text.strip():
                raise ValueError("benchmark row %d has empty review_text" % index)
            if label not in BINARY_LABELS:
                raise ValueError("benchmark row %d has invalid reference_label" % index)
            if SOURCE_CATEGORIES.get(source_file) != category:
                raise ValueError("benchmark row %d has invalid source attribution" % index)
            samples.append(
                BenchmarkSample(sample_id, text, label, source_file, category)
            )

    if len(samples) != 2 * SAMPLES_PER_CLASS:
        raise ValueError(
            "benchmark must contain exactly 100 rows; found %d" % len(samples)
        )
    label_counts = Counter(sample.reference_label for sample in samples)
    if any(label_counts[label] != SAMPLES_PER_CLASS for label in BINARY_LABELS):
        raise ValueError("benchmark must contain exactly 50 samples per binary class")
    normalized_texts = [normalize_text(sample.review_text) for sample in samples]
    if len(set(normalized_texts)) != len(normalized_texts):
        raise ValueError("benchmark contains duplicate normalized review text")
    return samples


def evaluate_benchmark(
    samples: list[BenchmarkSample],
    classifier: Callable[[str], SentimentLabel] = classify_sentiment,
) -> EvaluationResult:
    """Evaluate production predictions; Neutral remains an explicit output class."""
    actual_counts = Counter({label: 0 for label in BINARY_LABELS})
    predicted_counts = Counter({label: 0 for label in PREDICTION_LABELS})
    matrix = [[0 for _ in PREDICTION_LABELS] for _ in BINARY_LABELS]
    actual_index = {label: index for index, label in enumerate(BINARY_LABELS)}
    predicted_index = {label: index for index, label in enumerate(PREDICTION_LABELS)}

    for sample in samples:
        prediction = classifier(sample.review_text)
        if prediction not in PREDICTION_LABELS:
            raise ValueError("production classifier returned an unsupported label")
        actual_counts[sample.reference_label] += 1
        predicted_counts[prediction] += 1
        matrix[actual_index[sample.reference_label]][predicted_index[prediction]] += 1

    per_class = {}
    for label in BINARY_LABELS:
        row = actual_index[label]
        column = predicted_index[label]
        true_positive = matrix[row][column]
        false_positive = sum(matrix[r][column] for r in range(len(BINARY_LABELS))) - true_positive
        false_negative = sum(matrix[row]) - true_positive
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
        per_class[label] = ClassMetrics(
            support=actual_counts[label],
            precision=precision,
            recall=recall,
            f1=f1,
        )

    total = len(samples)
    correct = sum(matrix[index][index] for index in range(len(BINARY_LABELS)))
    return EvaluationResult(
        evaluated_samples=total,
        actual_counts=dict(actual_counts),
        predicted_counts=dict(predicted_counts),
        confusion_matrix=tuple(tuple(row) for row in matrix),
        accuracy=correct / total if total else 0.0,
        per_class=per_class,
        macro_precision=sum(m.precision for m in per_class.values()) / len(BINARY_LABELS),
        macro_recall=sum(m.recall for m in per_class.values()) / len(BINARY_LABELS),
        macro_f1=sum(m.f1 for m in per_class.values()) / len(BINARY_LABELS),
    )


def _print_result(result: EvaluationResult) -> None:
    print("External UCI benchmark; production classifier; no training or tuning.")
    print("Evaluated samples: %d" % result.evaluated_samples)
    print("Reference counts: Positive=%d, Negative=%d" % (
        result.actual_counts["Positive"],
        result.actual_counts["Negative"],
    ))
    print("Prediction counts: Positive=%d, Negative=%d, Neutral=%d" % (
        result.predicted_counts["Positive"],
        result.predicted_counts["Negative"],
        result.predicted_counts["Neutral"],
    ))
    print(
        "Neutral predictions are not coerced: they count as incorrect for accuracy "
        "and as false negatives for the actual binary class."
    )
    print("Per-class metrics (support, precision, recall, F1):")
    for label in BINARY_LABELS:
        metrics = result.per_class[label]
        print(
            "  %s: %d, %.4f, %.4f, %.4f"
            % (label, metrics.support, metrics.precision, metrics.recall, metrics.f1)
        )
    print("Confusion matrix (rows=reference; columns=predicted Positive, Negative, Neutral):")
    for label, row in zip(BINARY_LABELS, result.confusion_matrix):
        print("  %s: %s" % (label, ", ".join(str(value) for value in row)))
    print("Accuracy: %.4f" % result.accuracy)
    print("Macro precision: %.4f" % result.macro_precision)
    print("Macro recall: %.4f" % result.macro_recall)
    print("Macro-F1: %.4f" % result.macro_f1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "benchmark_csv",
        nargs="?",
        type=Path,
        default=DEFAULT_BENCHMARK_CSV,
        help="external benchmark CSV (default: the checked-in UCI subset)",
    )
    parser.add_argument(
        "--build-from-uci",
        type=Path,
        metavar="DIRECTORY",
        help="build the benchmark from the extracted UCI directory instead of evaluating",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="new output path required with --build-from-uci; existing files are not overwritten",
    )
    args = parser.parse_args(argv)

    try:
        if args.build_from_uci is not None:
            if args.output is None:
                parser.error("--output is required with --build-from-uci")
            samples = build_benchmark_samples(args.build_from_uci)
            write_benchmark_csv(samples, args.output)
            print("Created %d benchmark samples at %s" % (len(samples), args.output))
            print("Selection seed: %d" % RANDOM_SEED)
            print("Selected source-file counts: %s" % dict(sorted(
                Counter(sample.source_file for sample in samples).items()
            )))
            return 0
        if args.output is not None:
            parser.error("--output can only be used with --build-from-uci")
        samples = load_benchmark_csv(args.benchmark_csv)
        _print_result(evaluate_benchmark(samples))
        return 0
    except (OSError, csv.Error, ValueError) as exc:
        print("ERROR: external sentiment benchmark failed: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
