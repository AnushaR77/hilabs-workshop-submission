# Evaluation Report

## Quantitative Evaluation Summary

- Charts processed: 30
- Average event date accuracy: 0.6949
- Average attribute completeness: 0.6429

These scores are heuristic reliability estimates, not gold-label benchmark scores.
They are designed to surface likely failure modes such as OCR/header noise, schema gaps, cue mismatches, missing attributes, and weak subject or temporality grounding.

## Reliability Takeaways

- The strongest signal in this dataset is document-artifact leakage into extracted entities, especially for `PROCEDURE` and `TEST` labels.
- Date extraction is reasonably recoverable once nested relation metadata is read, but attribute coverage is still only moderate.
- Subject attribution is comparatively stable, while assertion and temporality remain noisy when the extracted span mixes chart content with surrounding OCR text.

## Error Heat-Map

### Entity Type Error Rate

| Metric | Rate | Heat |
|---|---:|:---:|
| MEDICINE | 0.5231 | #####..... |
| PROBLEM | 0.3150 | ###....... |
| PROCEDURE | 0.9031 | #########. |
| TEST | 0.7616 | ########.. |
| VITAL_NAME | 0.4421 | ####...... |
| IMMUNIZATION | 0.1595 | ##........ |
| MEDICAL_DEVICE | 0.3834 | ####...... |
| MENTAL_STATUS | 0.2304 | ##........ |
| SDOH | 0.2363 | ##........ |
| SOCIAL_HISTORY | 0.2043 | ##........ |

### Assertion Error Rate

| Metric | Rate | Heat |
|---|---:|:---:|
| POSITIVE | 0.4457 | ####...... |
| NEGATIVE | 0.0004 | .......... |
| UNCERTAIN | 0.4860 | #####..... |

### Temporality Error Rate

| Metric | Rate | Heat |
|---|---:|:---:|
| CURRENT | 0.2704 | ###....... |
| CLINICAL_HISTORY | 0.3123 | ###....... |
| UPCOMING | 0.1250 | #......... |
| UNCERTAIN | 0.0000 | .......... |

### Subject Error Rate

| Metric | Rate | Heat |
|---|---:|:---:|
| PATIENT | 0.0167 | .......... |
| FAMILY_MEMBER | 0.0000 | .......... |

## Top Systemic Weaknesses

The following dimensions have the highest estimated risk across the processed charts:

- Entity::PROCEDURE: 0.9031
- Entity::TEST: 0.7616
- Entity::MEDICINE: 0.5231
- Assertion::UNCERTAIN: 0.4860
- Assertion::POSITIVE: 0.4457

## Proposed Guardrails

- Add a pre-evaluation artifact filter for cover-page text, table headers, viewer UI fragments, repeated encounter labels, and other document-shell content before scoring extracted entities.
- Add section-aware validation so family history, assessment, plan, and medication sections are scored against different expectations.
- Reject or down-rank entities whose assertion or temporality labels contradict lexical evidence such as negation cues or future-plan cues.
- Require minimum attribute sets by entity type, for example dosage and frequency for medications or value and unit for labs and vitals.
- Add date normalization and consistency checks so future events are paired with valid dates and historical events do not leak into current problems.
- Route high-risk charts to human review when multiple reliability signals fail in the same entity or chart.

## Why The Pipeline Fails

- OCR and document-viewer text are being treated as clinical content, causing document titles and navigation fragments to be labeled as procedures or tests.
- Long extracted spans often blend the true mention with surrounding context, which weakens assertion and temporality grounding.
- Relation metadata exists, but some downstream reliability checks miss it unless they explicitly read nested `metadata_from_qa.relations`.
- Attribute coverage is inconsistent across entity types, especially outside medications, labs, and vitals.

## Method Notes

- `entity_type_error_rate` is estimated from type-specific lexical and structural mismatches.
- `assertion_error_rate` is estimated from polarity vs. cue conflicts such as negation or uncertainty words.
- `temporality_error_rate` is estimated from current/history/future label conflicts.
- `subject_error_rate` is estimated from family-history cue mismatches.
- `event_date_accuracy` rewards parseable dates that align with temporal cues.
- `attribute_completeness` measures presence of core fields and entity-specific metadata.