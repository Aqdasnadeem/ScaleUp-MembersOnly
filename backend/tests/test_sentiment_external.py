import tempfile
import unittest
from pathlib import Path

from evaluate_sentiment_external import (
    BenchmarkSample,
    SourceSample,
    build_benchmark_samples,
    evaluate_benchmark,
    load_benchmark_csv,
    normalize_text,
    read_uci_sources,
    select_benchmark_samples,
    write_benchmark_csv,
)


class ExternalSentimentBenchmarkTests(unittest.TestCase):
    def _source_samples(self):
        samples = []
        categories = (
            ("amazon_cells_labelled.txt", "Amazon"),
            ("imdb_labelled.txt", "IMDb"),
            ("yelp_labelled.txt", "Yelp"),
        )
        for label, prefix in (("Positive", "pos"), ("Negative", "neg")):
            for index in range(60):
                filename, category = categories[index % len(categories)]
                samples.append(
                    SourceSample(
                        review_text="%s sample %d" % (prefix, index),
                        reference_label=label,
                        source_file=filename,
                        source_dataset=category,
                    )
                )
        samples.append(
            SourceSample(
                review_text="  POS   SAMPLE 0 ",
                reference_label="Positive",
                source_file="imdb_labelled.txt",
                source_dataset="IMDb",
            )
        )
        return samples

    def test_normalization_collapses_case_and_whitespace(self):
        self.assertEqual(normalize_text(" Hello \tWORLD \n"), "hello world")

    def test_selection_is_reproducible_balanced_and_deduplicated(self):
        source_samples = self._source_samples()

        first = select_benchmark_samples(source_samples, seed=712)
        second = select_benchmark_samples(source_samples, seed=712)

        self.assertEqual(first, second)
        self.assertEqual(len(first), 100)
        self.assertEqual(
            [sample.sample_id for sample in first],
            [str(i) for i in range(1, 101)],
        )
        self.assertEqual(
            {
                label: sum(sample.reference_label == label for sample in first)
                for label in ("Positive", "Negative")
            },
            {"Positive": 50, "Negative": 50},
        )
        normalized = [normalize_text(sample.review_text) for sample in first]
        self.assertEqual(len(normalized), len(set(normalized)))

    def test_selection_fails_instead_of_reducing_sample_size(self):
        source_samples = self._source_samples()
        positive_samples = [
            sample
            for sample in source_samples
            if sample.reference_label == "Positive"
        ]
        negative_samples = [
            sample
            for sample in source_samples
            if sample.reference_label == "Negative"
        ][:49]
        with self.assertRaisesRegex(ValueError, "unique Negative samples"):
            select_benchmark_samples(positive_samples + negative_samples, seed=1)

    def test_reads_all_three_tsv_sources_and_maps_labels(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            files = (
                ("amazon_cells_labelled.txt", "Amazon"),
                ("imdb_labelled.txt", "IMDb"),
                ("yelp_labelled.txt", "Yelp"),
            )
            for filename, _ in files:
                (root / filename).write_text(
                    "sample positive\t1\nsample negative\t0\n",
                    encoding="utf-8",
                )

            samples = read_uci_sources(root)

        self.assertEqual(len(samples), 6)
        self.assertEqual(
            {sample.reference_label for sample in samples},
            {"Positive", "Negative"},
        )
        self.assertEqual(
            {sample.source_dataset for sample in samples},
            {"Amazon", "IMDb", "Yelp"},
        )

    def test_write_and_load_validates_benchmark_csv(self):
        samples = select_benchmark_samples(self._source_samples(), seed=10)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "benchmark.csv"
            write_benchmark_csv(samples, path)
            loaded = load_benchmark_csv(path)
            with self.assertRaises(FileExistsError):
                write_benchmark_csv(samples, path)

        self.assertEqual(loaded, samples)

    def test_neutral_predictions_are_reported_and_not_coerced(self):
        samples = [
            BenchmarkSample("1", "positive text", "Positive", "amazon_cells_labelled.txt", "Amazon"),
            BenchmarkSample("2", "negative text", "Negative", "yelp_labelled.txt", "Yelp"),
        ]
        predictions = {"positive text": "Neutral", "negative text": "Negative"}

        result = evaluate_benchmark(samples, classifier=lambda text: predictions[text])

        self.assertEqual(result.accuracy, 0.5)
        self.assertEqual(result.predicted_counts["Neutral"], 1)
        self.assertEqual(result.confusion_matrix, ((0, 0, 1), (0, 1, 0)))
        self.assertEqual(result.per_class["Positive"].recall, 0.0)
        self.assertEqual(result.per_class["Negative"].recall, 1.0)


if __name__ == "__main__":
    unittest.main()
