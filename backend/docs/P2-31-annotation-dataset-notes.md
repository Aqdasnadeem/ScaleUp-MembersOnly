# P2-31 annotation working dataset

> **INVALID FOR MODEL EVALUATION — DUPLICATE SYNTHETIC DATA**
>
> The 120-row generated source contains only 10 distinct review texts. The
> 100-row working subset also contains the same 10 distinct texts. Do not
> calculate accuracy or any other model-performance metric from this dataset.

- **Source:** `ScaleUp-MembersOnly-P2-27-P2-28/db/seed_files/files/feedback.csv` (generated seed/demo data from a separate project repository).
- **Text column:** `Review`
- **Source rows:** 120; all 120 have non-empty review text.
- **Selected rows:** 100.
- **Selection:** first 100 non-empty review texts in original CSV order. Sample IDs are assigned sequentially from 1 to 100. Ratings and other metadata were not used to select or label samples.
- **Duplicate-text limitation:** the source contains 10 distinct non-empty review texts. The selected 100 rows contain 90 duplicate rows beyond the first occurrence. This is a known limitation of the working set.

The source is generated demo data, **not verified genuine customer feedback**. Human annotation is pending. Two annotators must independently label each review as `Positive`, `Neutral`, or `Negative`; disagreements must be adjudicated and recorded in `adjudicated_label`.

Do not present this dataset as genuine customer feedback or as satisfying the official genuine-feedback acceptance criterion without approval. No labels have been generated or inferred.

The evaluator accepts this file as an argument:

```powershell
python backend\evaluate_sentiment.py backend\docs\sentiment-annotation-100-working.csv
```

Evaluation is not expected to succeed until adjudicated labels are entered; currently all annotation fields are blank.

## Source-aware genuine-feedback workflow

The original template has no source identifier. Use the separate
`sentiment-annotation-source-aware-template.csv` for a future approved dataset.
It is blank by design; do not copy reviews from the synthetic working CSV or
the external UCI benchmark into it.

The project team must provide at least 100 unique genuine feedback texts and
their source IDs, along with provenance/permission information. Two annotators
must label independently without seeing each other's labels. A human must
adjudicate disagreements and fill `adjudicated_label`; no script can verify
that annotation was truly independent or adjudication was genuinely human.

Before official evaluation, run the DB-independent preflight validator and
then the existing evaluator:

```powershell
python backend\validate_sentiment_annotations.py backend\docs\sentiment-annotation-source-aware-template.csv
python backend\evaluate_sentiment.py backend\docs\sentiment-annotation-source-aware-template.csv
```

The validator rejects incomplete annotations and duplicate normalized text;
it never changes or labels the input. It validates file structure and values,
not the authenticity of the source data.
