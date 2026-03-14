# HiLabs Workshop Submission

This repository contains a heuristic evaluation framework for measuring reliability risks in a clinical AI extraction pipeline.

## Repository Structure

```text
.
├── output/
├── report.md
└── test.py
```

## How To Run

Generate chart-level output reports and the aggregate markdown report:

```bash
python test.py workshop_test_data output --report report.md
```

For a single chart:

```bash
python test.py input.json output.json
```

## What The Evaluator Measures

- Entity type error rate
- Assertion error rate
- Temporality error rate
- Subject attribution error rate
- Event date accuracy
- Attribute completeness

## Notes

- The evaluator is heuristic and schema-tolerant.
- It reads nested `metadata_from_qa.relations` for dates and attributes.
- The raw workshop dataset is ignored in Git so the repo stays submission-focused.
