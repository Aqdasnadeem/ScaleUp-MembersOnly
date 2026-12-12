import csv

import pytest

from evaluate_sentiment import (
    NoEligibleSamplesError,
    evaluate_annotations,
    main,
)

FIELDS = (
    "sample_id",
    "review_text",
    "annotator_1",
    "annotator_2",
    "adjudicated_label",
)


def write_annotations(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def row(sample_id, review_text, label):
    return {
        "sample_id": sample_id,
        "review_text": review_text,
        "annotator_1": "",
        "annotator_2": "",
        "adjudicated_label": label,
    }


def test_empty_annotation_file_fails_clearly(tmp_path):
    annotation_file = tmp_path / "empty.csv"
    annotation_file.write_text("", encoding="utf-8")

    with pytest.raises(NoEligibleSamplesError, match="empty or has no header"):
        evaluate_annotations(annotation_file)


def test_missing_adjudicated_labels_are_skipped_not_assumed_neutral(tmp_path):
    annotation_file = tmp_path / "missing-labels.csv"
    write_annotations(
        annotation_file,
        [
            row("001", "I love this product!", ""),
            row("002", "It is a product.", "Neutral"),
        ],
    )

    result = evaluate_annotations(annotation_file)

    assert result.evaluated_samples == 1
    assert result.skipped_rows == 1
    assert result.actual_counts == {"Positive": 0, "Neutral": 1, "Negative": 0}


def test_file_with_no_adjudicated_samples_fails_without_fabricating_labels(tmp_path, capsys):
    annotation_file = tmp_path / "unlabelled.csv"
    write_annotations(annotation_file, [row("001", "It is a product.", "")])

    assert main([str(annotation_file)]) == 1
    captured = capsys.readouterr()
    assert "WARNING: 0 valid adjudicated samples" in captured.err
    assert "ERROR: no eligible samples" in captured.err


def test_invalid_sentiment_label_is_rejected(tmp_path):
    annotation_file = tmp_path / "invalid-label.csv"
    write_annotations(annotation_file, [row("001", "I love this product!", "Happy")])

    with pytest.raises(ValueError, match="invalid adjudicated_label on CSV row 2"):
        evaluate_annotations(annotation_file)


def test_all_three_supported_classes_are_counted(tmp_path):
    annotation_file = tmp_path / "three-classes.csv"
    write_annotations(
        annotation_file,
        [
            row("001", "I absolutely love this product!", "Positive"),
            row("002", "It is a product.", "Neutral"),
            row("003", "I hate this product. It broke immediately.", "Negative"),
        ],
    )

    result = evaluate_annotations(annotation_file)

    assert result.evaluated_samples == 3
    assert result.actual_counts == {"Positive": 1, "Neutral": 1, "Negative": 1}
    assert result.predicted_counts == {"Positive": 1, "Neutral": 1, "Negative": 1}
    assert result.confusion_matrix == ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def test_metrics_are_calculated_and_reported_for_a_known_non_perfect_dataset(
    tmp_path, capsys
):
    annotation_file = tmp_path / "known-metrics.csv"
    write_annotations(
        annotation_file,
        [
            row("001", "I absolutely love this product!", "Positive"),
            row("002", "It is a product.", "Positive"),
            row("003", "I hate this product. It broke immediately.", "Neutral"),
            row("004", "I hate this product. It broke immediately.", "Negative"),
        ],
    )

    result = evaluate_annotations(annotation_file)

    assert result.evaluated_samples == 4
    assert result.actual_counts == {"Positive": 2, "Neutral": 1, "Negative": 1}
    assert result.predicted_counts == {"Positive": 1, "Neutral": 1, "Negative": 2}
    assert result.confusion_matrix == ((1, 1, 0), (0, 0, 1), (0, 0, 1))
    assert result.accuracy == pytest.approx(0.5)
    assert result.macro_precision == pytest.approx(0.5)
    assert result.macro_recall == pytest.approx(0.5)
    assert result.macro_f1 == pytest.approx(4 / 9)

    assert main([str(annotation_file)]) == 0
    report = capsys.readouterr()
    assert "Accuracy: 0.5000" in report.out
    assert "Macro precision: 0.5000" in report.out
    assert "Macro recall: 0.5000" in report.out
    assert "Macro-F1: 0.4444" in report.out
    assert "Positive: 1, 1, 0" in report.out


def test_warns_when_fewer_than_100_samples_are_labelled(tmp_path, capsys):
    annotation_file = tmp_path / "few-labels.csv"
    write_annotations(annotation_file, [row("001", "It is a product.", "Neutral")])

    assert main([str(annotation_file)]) == 0
    captured = capsys.readouterr()
    assert "WARNING: only 1 valid adjudicated samples" in captured.err
    assert "Evaluated samples: 1" in captured.out


def test_evaluation_does_not_modify_source_csv(tmp_path):
    annotation_file = tmp_path / "read-only-source.csv"
    write_annotations(annotation_file, [row("001", "It is a product.", "Neutral")])
    original = annotation_file.read_bytes()

    evaluate_annotations(annotation_file)

    assert annotation_file.read_bytes() == original
