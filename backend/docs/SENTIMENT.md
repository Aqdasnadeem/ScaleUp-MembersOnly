# Feedback sentiment (P2-31)

## Classifier

The ingestion pipeline uses VADER (`vaderSentiment` 3.3.2), a local,
English-language, lexicon-and-rule-based sentiment analyzer designed for
short, informal text. It is not presented as a trained machine-learning model
and does not call a paid API. Its compound score is mapped with VADER's
standard thresholds:

- `>= 0.05`: `Positive`
- `<= -0.05`: `Negative`
- otherwise: `Neutral`

The only checked-in feedback examples are the four English review texts in
`db/seed.sql`. They support choosing an English analyzer for the repository's
sample data, but do **not** establish the language distribution of live
feedback. Live feedback was not inspected for this implementation. VADER may
misclassify non-English text, sarcasm, domain-specific wording, and nuanced
reviews; outputs are predictions, not verified labels or accuracy claims.
Ratings are neither used as inputs nor as ground truth.

Install the production backend dependencies, including VADER, from the
repository root with:

```powershell
python -m pip install -r backend\requirements.txt
```

## Stored values and migration

Apply `db/005_add_feedback_sentiment.up.sql` after migrations 001–004.
`feedback.sentiment_label` accepts only `Positive`, `Neutral`, or `Negative`.
It is nullable so existing rows stay explicitly unclassified; only new valid
feedback rows are assigned predictions by ingestion. The migration has not
been run against any database as part of this change.

Classification is deterministic and occurs during feedback transformation.
The label is passed through the existing staging `COPY` and inserted in the
same transaction as its feedback row. Existing business-scoped uniqueness,
deduplication, rollback, and worker retry behavior remain unchanged.

## Human evaluation

The annotation file is CSV with these columns:

```text
sample_id,review_text,annotator_1,annotator_2,adjudicated_label
```

`backend/docs/sentiment-annotation-template.csv` contains 100 numbered rows
with review text and labels intentionally blank. Sample actual customer
feedback for `review_text`; do not infer labels from ratings.

Two annotators independently label each review as exactly `Positive`,
`Neutral`, or `Negative`, filling their own columns without seeing the other's
answer. A third reviewer, or an agreed review process, resolves disagreements
and records the final decision in `adjudicated_label`. Leave unjudgeable
samples blank rather than guessing. The evaluator skips rows missing either
non-empty review text or adjudicated label, and fails on any non-empty label
outside the three accepted values.

Run the evaluator from the repository root:

```powershell
python backend\evaluate_sentiment.py
```

It reads the checked-in template by default. To evaluate another copy of the
annotated CSV, pass its path:

```powershell
python backend\evaluate_sentiment.py path\to\annotated-feedback.csv
```

The script calls the production `classify_sentiment()` function and does not
modify the input file. It reports evaluated and skipped row counts,
adjudicated and predicted class counts, accuracy, macro precision, macro
recall, macro-F1, and a confusion matrix (rows are adjudicated labels,
columns are predictions; order is `Positive`, `Neutral`, `Negative`). It
prints a warning below 100 eligible samples and exits with an error when none
are eligible.

Accuracy is the share of predictions that match adjudicated labels. Macro
precision, recall, and F1 calculate the respective metric for each of the
three classes and average them equally, so large classes do not dominate.
When a class has no examples or predictions, its undefined class metric is
counted as zero. The confusion matrix shows which classes are confused; its
diagonal contains correct predictions.

VADER is English-oriented. Its suitability must be checked against the actual
feedback language before interpreting results or relying on predictions; the
four English seed examples do not establish live language distribution. No
human labels have been supplied yet. The 100-sample accuracy acceptance
criterion remains pending until 100 genuine samples are labelled, adjudicated,
and evaluated.
