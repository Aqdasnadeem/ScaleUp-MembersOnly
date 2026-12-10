# P2-31 UCI external benchmark

## Dataset and attribution

This external benchmark uses the UCI **Sentiment Labelled Sentences** dataset:

- Source: <https://archive.ics.uci.edu/dataset/331/sentiment+labelled+sentences>
- DOI: `10.24432/C57604`
- License: CC BY 4.0 (<https://creativecommons.org/licenses/by/4.0/>)
- Required attribution: *Sentiment Labelled Sentences*, UCI Machine Learning Repository, DOI `10.24432/C57604`, licensed under CC BY 4.0.

The original dataset contains 3,000 sentences: 1,000 each from Amazon, IMDb, and Yelp, with 500 positive and 500 negative labels in each category. The benchmark labels are inherited from UCI; they were **not** independently assigned by the two P2-31 annotators.

## Reproducible subset

The checked-in CSV contains exactly 100 examples: 50 `Positive` and 50 `Negative`. UCI label `1` maps to `Positive`; label `0` maps to `Negative`. There is no `Neutral` reference class.

Sampling uses seed `31026`. The builder reads the Amazon, IMDb, and Yelp files in that fixed order, preserves each file's row order while forming the pool, and deduplicates globally using case-folded text with whitespace collapsed. Normalization is used only for duplicate detection; the original sentence is written to the CSV. It independently samples 50 unique rows per label with Python's seeded `random.Random.sample`, shuffles the selected rows with the same generator, and assigns sequential IDs from 1 to 100. The UCI source filename and category are retained.

At creation, the unique pool contained 1,488 Positive and 1,491 Negative sentences. Selected source-file counts:

| Source file | Category | Selected |
|---|---|---:|
| `amazon_cells_labelled.txt` | Amazon | 26 |
| `imdb_labelled.txt` | IMDb | 36 |
| `yelp_labelled.txt` | Yelp | 38 |

Build a new copy without overwriting an existing file:

```powershell
$uciDir = "path\to\uci-sentiment-labelled-sentences"
python backend\evaluate_sentiment_external.py --build-from-uci $uciDir --output backend\docs\sentiment-uci-external-benchmark-100.csv
```

The builder refuses an existing output path. The default sampling seed is fixed in the script.

## Evaluation and limitations

Run the external benchmark evaluator with:

```powershell
python backend\evaluate_sentiment_external.py
```

It calls the production `app.sentiment.classify_sentiment()` function; it does not train or tune a model. Since the production classifier may return `Neutral` but UCI has only binary reference labels, Neutral predictions are shown separately, are not coerced, count as incorrect for accuracy, and count as false negatives for the corresponding reference class. The confusion matrix has Positive and Negative reference rows and Positive, Negative, and Neutral prediction columns.

This is an external benchmark, **not ScaleUp customer feedback**. Its product-review domains differ from ScaleUp feedback. Results must not be represented as official P2-31 hand-annotated accuracy or as satisfying the genuine-feedback acceptance criterion.
