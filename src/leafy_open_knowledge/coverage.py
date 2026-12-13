"""Reproducible language and evidence coverage reports for vernacular assertions."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from leafy_open_knowledge.validator import validate_vernacular_coverage_report, validate_vernacular_jsonl_file

REPORT_SCHEMA_VERSION = "1.0.0"

COVERAGE_LIMITATIONS = [
    "Coverage describes only the supplied snapshot and is not a measure of global completeness.",
    "Distinct BCP 47 tags include regional and script variants; they are not counts of distinct language communities.",
    "Primary language subtags are syntactic groupings, not proof that two tags represent the same language.",
    "Only explicit four-letter script subtags are counted; no script is inferred from Unicode text.",
    "Non-ASCII counts include accented Latin characters and are not a non-Latin script classifier.",
    "A source reference is evidence metadata, not an independent assessment of reference quality.",
]


def _explicit_script_subtag(language_tag: str) -> str | None:
    """Return an explicit BCP 47 script subtag without inferring a default script."""
    for subtag in language_tag.split("-")[1:]:
        if len(subtag) == 4 and subtag.isalpha():
            return subtag.lower()
    return None


def build_vernacular_coverage_report(path: str | Path) -> dict[str, Any]:
    """Build deterministic coverage metrics from a validated vernacular JSONL snapshot."""
    file_path = Path(path)
    errors = validate_vernacular_jsonl_file(file_path)
    if errors:
        raise ValueError("Invalid vernacular JSONL:\n" + "\n".join(errors[:20]))

    records: list[dict[str, Any]] = []
    with file_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                records.append(json.loads(line))
    if not records:
        raise ValueError("Cannot build a coverage report from an empty JSONL file")

    language_tags: Counter[str] = Counter()
    primary_languages: Counter[str] = Counter()
    explicit_scripts: Counter[str] = Counter()
    taxa: Counter[str] = Counter()
    evidence_classes: Counter[str] = Counter()
    review_statuses: Counter[str] = Counter()
    assertion_ids: Counter[str] = Counter()
    statement_ids: Counter[str] = Counter()
    reference_nodes: set[str] = set()
    source_reference_rows = 0
    assertions_with_references = 0
    non_ascii_assertions = 0
    retrieved_at: set[str] = set()
    source_sets: set[tuple[str, str, str, str]] = set()
    backbones: set[tuple[str, str]] = set()

    for record in records:
        language_tag = record["language"]["bcp47"]
        language_tags[language_tag] += 1
        primary_languages[language_tag.split("-")[0]] += 1
        script = _explicit_script_subtag(language_tag)
        if script:
            explicit_scripts[script] += 1

        taxon_id = record["taxon_ref"]["taxon_id"]
        taxa[taxon_id] += 1
        evidence_classes[record["evidence_class"]] += 1
        review_statuses[record["review_status"]] += 1
        assertion_ids[record["assertion_id"]] += 1
        statement_id = record["provenance"]["source_statement_id"]
        statement_ids[statement_id] += 1

        name = record["name"]["verbatim"]
        if any(ord(character) > 127 for character in name):
            non_ascii_assertions += 1

        provenance = record["provenance"]
        retrieved_at.add(provenance["retrieved_at"])
        source_sets.add((
            provenance["provider"],
            provenance["dataset"],
            provenance["license"],
            provenance["license_url"],
        ))
        taxon_ref = record["taxon_ref"]
        backbones.add((taxon_ref["provider"], taxon_ref["dataset_release"]))

        references = provenance.get("source_references", [])
        if references:
            assertions_with_references += 1
        source_reference_rows += len(references)
        for reference in references:
            reference_node_id = reference.get("reference_node_id")
            if isinstance(reference_node_id, str) and reference_node_id:
                reference_nodes.add(reference_node_id)

    duplicate_assertions = sum(count - 1 for count in assertion_ids.values() if count > 1)
    duplicate_statements = sum(count - 1 for count in statement_ids.values() if count > 1)
    report = {
        "report_schema_version": REPORT_SCHEMA_VERSION,
        "dataset": "Wikidata P1843 vernacular-name assertions",
        "retrieved_at": sorted(retrieved_at),
        "source_sets": [
            {
                "provider": provider,
                "dataset": dataset,
                "license": license_name,
                "license_url": license_url,
            }
            for provider, dataset, license_name, license_url in sorted(source_sets)
        ],
        "taxonomic_backbones": [
            {"provider": provider, "dataset_release": release}
            for provider, release in sorted(backbones)
        ],
        "metrics": {
            "assertion_count": len(records),
            "taxa_with_assertions": len(taxa),
            "language_tag_count": len(language_tags),
            "primary_language_subtag_count": len(primary_languages),
            "assertions_with_references": assertions_with_references,
            "reference_row_count": source_reference_rows,
            "unique_reference_node_count": len(reference_nodes),
            "non_ascii_name_assertion_count": non_ascii_assertions,
            "duplicate_assertion_id_count": duplicate_assertions,
            "duplicate_statement_id_count": duplicate_statements,
        },
        "language_tag_counts": dict(sorted(language_tags.items())),
        "primary_language_counts": dict(sorted(primary_languages.items())),
        "explicit_script_subtag_counts": dict(sorted(explicit_scripts.items())),
        "taxon_assertion_counts": dict(sorted(taxa.items())),
        "evidence_class_counts": dict(sorted(evidence_classes.items())),
        "review_status_counts": dict(sorted(review_statuses.items())),
        "limitations": COVERAGE_LIMITATIONS.copy(),
    }
    errors = validate_vernacular_coverage_report(report)
    if errors:
        raise ValueError("Generated coverage report failed validation: " + "; ".join(errors))
    return report


def write_vernacular_coverage_report(report: dict[str, Any], output_path: str | Path) -> Path:
    """Write a validated coverage report atomically as UTF-8 JSON."""
    errors = validate_vernacular_coverage_report(report)
    if errors:
        raise ValueError("Invalid coverage report: " + "; ".join(errors))
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(destination)
    return destination
