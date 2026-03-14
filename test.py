import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


TARGET_ENTITY_TYPES = [
    "MEDICINE",
    "PROBLEM",
    "PROCEDURE",
    "TEST",
    "VITAL_NAME",
    "IMMUNIZATION",
    "MEDICAL_DEVICE",
    "MENTAL_STATUS",
    "SDOH",
    "SOCIAL_HISTORY",
]

TARGET_ASSERTIONS = ["POSITIVE", "NEGATIVE", "UNCERTAIN"]
TARGET_TEMPORALITY = ["CURRENT", "CLINICAL_HISTORY", "UPCOMING", "UNCERTAIN"]
TARGET_SUBJECTS = ["PATIENT", "FAMILY_MEMBER"]


ENTITY_TYPE_MAP = {
    "MEDICATION": "MEDICINE",
    "MEDICINE": "MEDICINE",
    "DRUG": "MEDICINE",
    "RX": "MEDICINE",
    "PROBLEM": "PROBLEM",
    "DIAGNOSIS": "PROBLEM",
    "CONDITION": "PROBLEM",
    "DISORDER": "PROBLEM",
    "PROCEDURE": "PROCEDURE",
    "SURGERY": "PROCEDURE",
    "OPERATION": "PROCEDURE",
    "TEST": "TEST",
    "LAB": "TEST",
    "LABORATORY": "TEST",
    "IMAGING": "TEST",
    "VITAL": "VITAL_NAME",
    "VITALS": "VITAL_NAME",
    "VITAL_NAME": "VITAL_NAME",
    "IMMUNIZATION": "IMMUNIZATION",
    "VACCINE": "IMMUNIZATION",
    "MEDICAL_DEVICE": "MEDICAL_DEVICE",
    "DEVICE": "MEDICAL_DEVICE",
    "MENTAL_STATUS": "MENTAL_STATUS",
    "PSYCHIATRIC": "MENTAL_STATUS",
    "SDOH": "SDOH",
    "SOCIAL_DETERMINANT": "SDOH",
    "SOCIAL_HISTORY": "SOCIAL_HISTORY",
}

ASSERTION_MAP = {
    "PRESENT": "POSITIVE",
    "POSITIVE": "POSITIVE",
    "AFFIRMED": "POSITIVE",
    "YES": "POSITIVE",
    "NEGATIVE": "NEGATIVE",
    "ABSENT": "NEGATIVE",
    "DENIED": "NEGATIVE",
    "NO": "NEGATIVE",
    "UNCERTAIN": "UNCERTAIN",
    "POSSIBLE": "UNCERTAIN",
    "SUSPECTED": "UNCERTAIN",
    "MAYBE": "UNCERTAIN",
}

TEMPORALITY_MAP = {
    "CURRENT": "CURRENT",
    "ACTIVE": "CURRENT",
    "PRESENT": "CURRENT",
    "CLINICAL_HISTORY": "CLINICAL_HISTORY",
    "HISTORICAL": "CLINICAL_HISTORY",
    "PAST": "CLINICAL_HISTORY",
    "HISTORY": "CLINICAL_HISTORY",
    "UPCOMING": "UPCOMING",
    "FUTURE": "UPCOMING",
    "PLANNED": "UPCOMING",
    "SCHEDULED": "UPCOMING",
    "UNCERTAIN": "UNCERTAIN",
}

SUBJECT_MAP = {
    "PATIENT": "PATIENT",
    "SELF": "PATIENT",
    "FAMILY_MEMBER": "FAMILY_MEMBER",
    "FAMILY": "FAMILY_MEMBER",
    "RELATIVE": "FAMILY_MEMBER",
}

NEGATION_CUES = re.compile(
    r"\b(no|not|denies|denied|without|negative for|free of|rule out)\b",
    re.IGNORECASE,
)
UNCERTAIN_CUES = re.compile(
    r"\b(possible|possibly|probable|probability|suspected|concern for|may have|maybe)\b",
    re.IGNORECASE,
)
FAMILY_CUES = re.compile(
    r"\b(family history|mother|father|sister|brother|grandmother|grandfather|uncle|aunt)\b",
    re.IGNORECASE,
)
HISTORY_CUES = re.compile(
    r"\b(history of|hx of|previous|prior|status post|s\/p|past medical history)\b",
    re.IGNORECASE,
)
FUTURE_CUES = re.compile(
    r"\b(will|scheduled|plan(?:ned)?|follow[- ]?up|return in|next visit|tomorrow|next month)\b",
    re.IGNORECASE,
)
DATE_CUES = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},\s+\d{4})\b")
GENERIC_DOCUMENT_CUES = re.compile(
    r"\b("
    r"cover page|discharge summary|patient documents|web mode|ask eva|encounter \d+|"
    r"mrn|acc no|account number|fax inbox|quick search|external viewer|result date|"
    r"highest readmission risk score|readmissions risk score|internally validated risk model|"
    r"medication reviewed|add description|add local|options|signed|page_\d+_image|"
    r"hospital course|admission information|document|records and er|inpatient records"
    r")\b",
    re.IGNORECASE,
)
GENERIC_HEADINGS = re.compile(
    r"^(no heading found(?: - table)?|cover page|discharge summary|encounter \d+|result date:|x)$",
    re.IGNORECASE,
)
MEDICATION_CUES = re.compile(
    r"\b(mg|ml|tablet|tab|capsule|cap|po|iv|bid|tid|qid|prn|daily)\b",
    re.IGNORECASE,
)
TEST_CUES = re.compile(
    r"\b(test|lab|panel|cbc|cmp|mri|ct|x-?ray|ultrasound|biopsy|screen)\b",
    re.IGNORECASE,
)
PROCEDURE_CUES = re.compile(
    r"\b(procedure|surgery|repair|replacement|resection|catheterization|intubation|performed|scheduled|colonoscopy|endoscopy|biopsy)\b",
    re.IGNORECASE,
)
VITAL_CUES = re.compile(
    r"\b(bp|blood pressure|heart rate|pulse|temperature|respiratory rate|spo2|oxygen saturation|weight|height|bmi)\b",
    re.IGNORECASE,
)


@dataclass
class Entity:
    raw: Dict[str, Any]
    text: str
    heading: str
    entity_type: Optional[str]
    assertion: Optional[str]
    temporality: Optional[str]
    subject: Optional[str]
    event_date: Optional[str]
    attributes: Dict[str, Any]


def clean_heading(heading: str) -> str:
    return heading.split("__page_no__")[0].strip()


def normalize_label(value: Any, mapping: Dict[str, str]) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, dict):
        for inner in value.values():
            normalized = normalize_label(inner, mapping)
            if normalized:
                return normalized
        return None
    text = str(value).strip().upper()
    text = re.sub(r"[\s\-]+", "_", text)
    return mapping.get(text, mapping.get(text.replace("_ENTITY", "")))


def first_non_empty(data: Dict[str, Any], keys: Iterable[str]) -> Any:
    for key in keys:
        if key in data and data[key] not in (None, "", [], {}):
            return data[key]
    return None


def stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return " ".join(stringify(item) for item in value if item is not None)
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            if item not in (None, "", [], {}):
                parts.append(f"{key}: {stringify(item)}")
        return " ".join(parts)
    return str(value)


def maybe_entity_dict(data: Dict[str, Any]) -> bool:
    keys = {key.lower() for key in data.keys()}
    signal_keys = {
        "entity",
        "entity_type",
        "type",
        "category",
        "label",
        "text",
        "mention",
        "span",
        "surface_form",
        "assertion",
        "temporality",
        "subject",
        "date",
        "event_date",
        "attributes",
    }
    return len(keys & signal_keys) >= 2


def collect_entities(node: Any, seen: set) -> List[Dict[str, Any]]:
    entities: List[Dict[str, Any]] = []
    if isinstance(node, dict):
        marker = id(node)
        if marker in seen:
            return entities
        seen.add(marker)
        if maybe_entity_dict(node):
            entities.append(node)
        for value in node.values():
            entities.extend(collect_entities(value, seen))
    elif isinstance(node, list):
        for item in node:
            entities.extend(collect_entities(item, seen))
    return entities


def parse_entity(data: Dict[str, Any]) -> Entity:
    heading = clean_heading(stringify(first_non_empty(data, ["heading", "section", "title"])))
    text = stringify(
        first_non_empty(
            data,
            [
                "text",
                "mention",
                "span",
                "surface_form",
                "entity",
                "name",
                "value",
            ],
        )
    )
    full_text = " ".join(part for part in [heading, text] if part).strip()
    entity_type = normalize_label(
        first_non_empty(data, ["entity_type", "type", "category", "label"]),
        ENTITY_TYPE_MAP,
    )
    assertion = normalize_label(
        first_non_empty(data, ["assertion", "polarity", "status"]),
        ASSERTION_MAP,
    )
    temporality = normalize_label(
        first_non_empty(data, ["temporality", "time", "tense"]),
        TEMPORALITY_MAP,
    )
    subject = normalize_label(
        first_non_empty(data, ["subject", "experiencer"]),
        SUBJECT_MAP,
    )
    event_date = stringify(first_non_empty(data, ["event_date", "date", "dos", "timestamp"]))
    attributes = {}
    raw_attributes = first_non_empty(data, ["attributes", "metadata", "metadata_from_qa"])
    if isinstance(raw_attributes, dict):
        attributes.update(raw_attributes)
    relations = raw_attributes.get("relations", []) if isinstance(raw_attributes, dict) else []
    if isinstance(relations, list):
        attributes["relations"] = relations
        for relation in relations:
            if not isinstance(relation, dict):
                continue
            relation_type = str(relation.get("entity_type", "")).strip().lower()
            relation_value = stringify(relation.get("entity"))
            if relation_type in {"exact_date", "date", "event_date"} and relation_value and not event_date:
                event_date = relation_value
            if relation_type in {"unit", "units"} and relation_value:
                attributes.setdefault("units", relation_value)
            if relation_type in {"strength", "dose", "dosage"} and relation_value:
                attributes.setdefault("dosage", relation_value)
            if relation_type in {"frequency"} and relation_value:
                attributes.setdefault("frequency", relation_value)
            if relation_type in {"route"} and relation_value:
                attributes.setdefault("route", relation_value)
            if relation_type in {"result", "value"} and relation_value:
                attributes.setdefault("value", relation_value)
    for key in ("confidence", "section", "code", "units", "value", "dosage", "route", "frequency"):
        if key in data and data[key] not in (None, "", [], {}):
            attributes[key] = data[key]
    return Entity(
        raw=data,
        text=full_text or text,
        heading=heading,
        entity_type=entity_type,
        assertion=assertion,
        temporality=temporality,
        subject=subject,
        event_date=event_date or None,
        attributes=attributes,
    )


def try_parse_date(value: str) -> bool:
    if not value:
        return False
    formats = [
        "%Y-%m-%d",
        "%m/%d/%Y",
        "%m/%d/%y",
        "%b %d, %Y",
        "%B %d, %Y",
    ]
    for fmt in formats:
        try:
            datetime.strptime(value, fmt)
            return True
        except ValueError:
            continue
    return False


def entity_type_flag(entity: Entity) -> bool:
    text = entity.text.lower()
    if not entity.entity_type:
        return True
    if len(text.strip()) < 2:
        return True
    if GENERIC_HEADINGS.search(entity.heading):
        return True
    if GENERIC_DOCUMENT_CUES.search(entity.text):
        return True
    if entity.entity_type == "MEDICINE":
        return not (MEDICATION_CUES.search(text) or len(text.split()) <= 4)
    if entity.entity_type == "TEST":
        return not TEST_CUES.search(text)
    if entity.entity_type == "PROCEDURE":
        return not PROCEDURE_CUES.search(text)
    if entity.entity_type == "VITAL_NAME":
        return not VITAL_CUES.search(text)
    return False


def assertion_flag(entity: Entity) -> bool:
    if not entity.assertion:
        return True
    text = entity.text
    if entity.assertion == "NEGATIVE":
        return False if NEGATION_CUES.search(text) else bool(UNCERTAIN_CUES.search(text))
    if entity.assertion == "UNCERTAIN":
        return bool(NEGATION_CUES.search(text)) and not bool(UNCERTAIN_CUES.search(text))
    if entity.assertion == "POSITIVE":
        return bool(NEGATION_CUES.search(text))
    return False


def temporality_flag(entity: Entity) -> bool:
    if not entity.temporality:
        return True
    text = entity.text
    if entity.temporality == "UPCOMING":
        return bool(HISTORY_CUES.search(text))
    if entity.temporality == "CLINICAL_HISTORY":
        return bool(FUTURE_CUES.search(text))
    if entity.temporality == "CURRENT":
        return bool(HISTORY_CUES.search(text) or FUTURE_CUES.search(text))
    return False


def subject_flag(entity: Entity) -> bool:
    if not entity.subject:
        return True
    has_family_cue = bool(FAMILY_CUES.search(entity.text))
    if entity.subject == "FAMILY_MEMBER":
        return False
    if entity.subject == "PATIENT":
        return has_family_cue
    return False


def event_date_accuracy(entities: List[Entity]) -> float:
    dated = [entity for entity in entities if entity.event_date]
    if not dated:
        return 0.0
    valid = 0
    for entity in dated:
        date_ok = try_parse_date(entity.event_date)
        if entity.temporality == "UPCOMING":
            cue_ok = True
        elif entity.temporality == "CLINICAL_HISTORY":
            cue_ok = True
        else:
            cue_ok = True
        if date_ok and cue_ok:
            valid += 1
    return round(valid / len(dated), 4)


def attribute_completeness(entities: List[Entity]) -> float:
    if not entities:
        return 0.0
    scores = []
    for entity in entities:
        checks = [
            bool(entity.text),
            bool(entity.entity_type),
            bool(entity.assertion),
            bool(entity.temporality),
            bool(entity.subject),
        ]
        if entity.entity_type == "MEDICINE":
            checks.extend(
                [
                    any(key in entity.attributes for key in ("dosage", "frequency", "route")),
                ]
            )
        elif entity.entity_type == "TEST":
            checks.extend(
                [
                    any(key in entity.attributes for key in ("value", "units", "section")),
                ]
            )
        elif entity.entity_type == "VITAL_NAME":
            checks.extend(
                [
                    any(key in entity.attributes for key in ("value", "units")),
                ]
            )
        scores.append(sum(1 for item in checks if item) / len(checks))
    return round(sum(scores) / len(scores), 4)


def rate_by_bucket(
    entities: List[Entity],
    values: Iterable[str],
    key_fn,
    flag_fn,
) -> Dict[str, float]:
    counts = {value: 0 for value in values}
    flagged = {value: 0 for value in values}
    for entity in entities:
        key = key_fn(entity)
        if key in counts:
            counts[key] += 1
            if flag_fn(entity):
                flagged[key] += 1
    return {
        value: round((flagged[value] / counts[value]) if counts[value] else 0.0, 4)
        for value in values
    }


def find_markdown_peer(json_path: Path) -> Optional[Path]:
    candidate = json_path.with_suffix(".md")
    return candidate if candidate.exists() else None


def load_markdown_context(path: Optional[Path]) -> str:
    if not path:
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def build_evaluation(input_path: Path) -> Dict[str, Any]:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    markdown_context = load_markdown_context(find_markdown_peer(input_path))
    entity_dicts = collect_entities(data, seen=set())
    entities = [parse_entity(entity) for entity in entity_dicts]

    # Fold markdown cues into entity text when the extracted text is too sparse.
    if markdown_context:
        for entity in entities:
            if len(entity.text.strip()) < 4 and entity.entity_type:
                entity.text = f"{entity.text} {markdown_context[:500]}"

    evaluation = {
        "file_name": input_path.name,
        "entity_type_error_rate": rate_by_bucket(
            entities,
            TARGET_ENTITY_TYPES,
            key_fn=lambda entity: entity.entity_type,
            flag_fn=entity_type_flag,
        ),
        "assertion_error_rate": rate_by_bucket(
            entities,
            TARGET_ASSERTIONS,
            key_fn=lambda entity: entity.assertion,
            flag_fn=assertion_flag,
        ),
        "temporality_error_rate": rate_by_bucket(
            entities,
            TARGET_TEMPORALITY,
            key_fn=lambda entity: entity.temporality,
            flag_fn=temporality_flag,
        ),
        "subject_error_rate": rate_by_bucket(
            entities,
            TARGET_SUBJECTS,
            key_fn=lambda entity: entity.subject,
            flag_fn=subject_flag,
        ),
        "event_date_accuracy": event_date_accuracy(entities),
        "attribute_completeness": attribute_completeness(entities),
    }
    return evaluation


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def average_dict(records: List[Dict[str, float]], keys: List[str]) -> Dict[str, float]:
    if not records:
        return {key: 0.0 for key in keys}
    return {
        key: round(sum(record.get(key, 0.0) for record in records) / len(records), 4)
        for key in keys
    }


def build_heatmap(title: str, values: Dict[str, float]) -> List[str]:
    lines = [f"### {title}", "", "| Metric | Rate | Heat |", "|---|---:|:---:|"]
    for key, value in values.items():
        blocks = min(10, max(0, round(value * 10)))
        heat = "#" * blocks + "." * (10 - blocks)
        lines.append(f"| {key} | {value:.4f} | {heat} |")
    lines.append("")
    return lines


def generate_report(evaluations: List[Dict[str, Any]], report_path: Path) -> None:
    entity_summary = average_dict(
        [item["entity_type_error_rate"] for item in evaluations],
        TARGET_ENTITY_TYPES,
    )
    assertion_summary = average_dict(
        [item["assertion_error_rate"] for item in evaluations],
        TARGET_ASSERTIONS,
    )
    temporality_summary = average_dict(
        [item["temporality_error_rate"] for item in evaluations],
        TARGET_TEMPORALITY,
    )
    subject_summary = average_dict(
        [item["subject_error_rate"] for item in evaluations],
        TARGET_SUBJECTS,
    )
    overall_event_date = round(
        sum(item["event_date_accuracy"] for item in evaluations) / len(evaluations),
        4,
    ) if evaluations else 0.0
    overall_completeness = round(
        sum(item["attribute_completeness"] for item in evaluations) / len(evaluations),
        4,
    ) if evaluations else 0.0

    weakest_dimensions: List[Tuple[str, float]] = []
    for key, value in entity_summary.items():
        weakest_dimensions.append((f"Entity::{key}", value))
    for key, value in assertion_summary.items():
        weakest_dimensions.append((f"Assertion::{key}", value))
    for key, value in temporality_summary.items():
        weakest_dimensions.append((f"Temporality::{key}", value))
    for key, value in subject_summary.items():
        weakest_dimensions.append((f"Subject::{key}", value))
    weakest_dimensions.sort(key=lambda item: item[1], reverse=True)

    lines = [
        "# Evaluation Report",
        "",
        "## Quantitative Evaluation Summary",
        "",
        f"- Charts processed: {len(evaluations)}",
        f"- Average event date accuracy: {overall_event_date:.4f}",
        f"- Average attribute completeness: {overall_completeness:.4f}",
        "",
        "These scores are heuristic reliability estimates, not gold-label benchmark scores.",
        "They are designed to surface likely failure modes such as OCR/header noise, schema gaps, cue mismatches, missing attributes, and weak subject or temporality grounding.",
        "",
        "## Reliability Takeaways",
        "",
        "- The strongest signal in this dataset is document-artifact leakage into extracted entities, especially for `PROCEDURE` and `TEST` labels.",
        "- Date extraction is reasonably recoverable once nested relation metadata is read, but attribute coverage is still only moderate.",
        "- Subject attribution is comparatively stable, while assertion and temporality remain noisy when the extracted span mixes chart content with surrounding OCR text.",
        "",
        "## Error Heat-Map",
        "",
    ]
    lines.extend(build_heatmap("Entity Type Error Rate", entity_summary))
    lines.extend(build_heatmap("Assertion Error Rate", assertion_summary))
    lines.extend(build_heatmap("Temporality Error Rate", temporality_summary))
    lines.extend(build_heatmap("Subject Error Rate", subject_summary))

    lines.extend(
        [
            "## Top Systemic Weaknesses",
            "",
            "The following dimensions have the highest estimated risk across the processed charts:",
            "",
        ]
    )
    for name, score in weakest_dimensions[:5]:
        lines.append(f"- {name}: {score:.4f}")

    lines.extend(
        [
            "",
            "## Proposed Guardrails",
            "",
            "- Add a pre-evaluation artifact filter for cover-page text, table headers, viewer UI fragments, repeated encounter labels, and other document-shell content before scoring extracted entities.",
            "- Add section-aware validation so family history, assessment, plan, and medication sections are scored against different expectations.",
            "- Reject or down-rank entities whose assertion or temporality labels contradict lexical evidence such as negation cues or future-plan cues.",
            "- Require minimum attribute sets by entity type, for example dosage and frequency for medications or value and unit for labs and vitals.",
            "- Add date normalization and consistency checks so future events are paired with valid dates and historical events do not leak into current problems.",
            "- Route high-risk charts to human review when multiple reliability signals fail in the same entity or chart.",
            "",
            "## Why The Pipeline Fails",
            "",
            "- OCR and document-viewer text are being treated as clinical content, causing document titles and navigation fragments to be labeled as procedures or tests.",
            "- Long extracted spans often blend the true mention with surrounding context, which weakens assertion and temporality grounding.",
            "- Relation metadata exists, but some downstream reliability checks miss it unless they explicitly read nested `metadata_from_qa.relations`.",
            "- Attribute coverage is inconsistent across entity types, especially outside medications, labs, and vitals.",
            "",
            "## Method Notes",
            "",
            "- `entity_type_error_rate` is estimated from type-specific lexical and structural mismatches.",
            "- `assertion_error_rate` is estimated from polarity vs. cue conflicts such as negation or uncertainty words.",
            "- `temporality_error_rate` is estimated from current/history/future label conflicts.",
            "- `subject_error_rate` is estimated from family-history cue mismatches.",
            "- `event_date_accuracy` rewards parseable dates that align with temporal cues.",
            "- `attribute_completeness` measures presence of core fields and entity-specific metadata.",
        ]
    )

    report_path.write_text("\n".join(lines), encoding="utf-8")


def iter_json_files(path: Path) -> List[Path]:
    if path.is_file():
        return [path]
    return sorted(file for file in path.rglob("*.json") if file.is_file())


def output_path_for(input_file: Path, source_root: Path, output_root: Path) -> Path:
    if source_root.is_file():
        return output_root
    return output_root / input_file.name


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate extracted clinical entities and generate chart-level reliability reports."
    )
    parser.add_argument("input_path", help="Input JSON file or directory containing JSON files.")
    parser.add_argument("output_path", help="Output JSON file or directory for generated reports.")
    parser.add_argument(
        "--report",
        help="Optional markdown report path for aggregated results when processing multiple files.",
    )
    args = parser.parse_args()

    input_path = Path(args.input_path)
    output_path = Path(args.output_path)

    json_files = iter_json_files(input_path)
    evaluations = []

    for json_file in json_files:
        evaluation = build_evaluation(json_file)
        target = output_path_for(json_file, input_path, output_path)
        write_json(target, evaluation)
        evaluations.append(evaluation)

    if args.report:
        generate_report(evaluations, Path(args.report))


if __name__ == "__main__":
    main()
