"""Reproducible language and evidence coverage reports for vernacular assertions."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from leafy_open_knowledge.validator import (
    open_vernacular_jsonl,
    validate_vernacular_coverage_report,
    validate_vernacular_jsonl_file,
)

REPORT_SCHEMA_VERSION = "1.0.0"

COVERAGE_LIMITATIONS = [
    "Coverage describes only the supplied snapshot and is not a measure of global completeness.",
    "Distinct BCP 47 tags include regional and script variants; they are not counts of distinct language communities.",
    "Primary language subtags are syntactic groupings, not proof that two tags represent the same language.",
    "Only explicit four-letter script subtags are counted; no script is inferred from Unicode text.",
    "Only explicit BCP 47 region subtags are counted; they are tag metadata, not evidence of geographic usage scope.",
    "Non-ASCII counts include accented Latin characters and are not a non-Latin script classifier.",
    "A source reference is evidence metadata, not an independent assessment of reference quality.",
]


def _explicit_language_subtags(language_tag: str) -> tuple[str | None, str | None]:
    """Return explicit BCP 47 script and region subtags in their grammar positions."""
    subtags = language_tag.split("-")
    if not subtags:
        return None, None

    index = 1
    language = subtags[0]
    if len(language) in (2, 3):
        extlang_count = 0
        while (
            index < len(subtags)
            and extlang_count < 3
            and len(subtags[index]) == 3
            and subtags[index].isalpha()
        ):
            index += 1
            extlang_count += 1

    script = None
    region = None
    if index < len(subtags) and len(subtags[index]) == 4 and subtags[index].isalpha():
        script = subtags[index].lower()
        index += 1
    if index < len(subtags):
        candidate = subtags[index]
        if (len(candidate) == 2 and candidate.isalpha()) or (
            len(candidate) == 3 and candidate.isdigit()
        ):
            region = candidate.upper()
    return script, region


def _explicit_script_subtag(language_tag: str) -> str | None:
    """Return an explicit BCP 47 script subtag without inferring a default script."""
    return _explicit_language_subtags(language_tag)[0]


def _explicit_region_subtag(language_tag: str) -> str | None:
    """Return an explicit BCP 47 region subtag, not a geographic usage claim."""
    return _explicit_language_subtags(language_tag)[1]


def build_vernacular_coverage_report(path: str | Path) -> dict[str, Any]:
    """Build deterministic coverage metrics from a validated, streamed JSONL snapshot."""
    file_path = Path(path)
    errors = validate_vernacular_jsonl_file(file_path)
    if errors:
        raise ValueError("Invalid vernacular JSONL:\n" + "\n".join(errors[:20]))

    language_tags: Counter[str] = Counter()
    primary_languages: Counter[str] = Counter()
    explicit_scripts: Counter[str] = Counter()
    explicit_regions: Counter[str] = Counter()
    taxa: Counter[tuple[str, str, str]] = Counter()
    evidence_classes: Counter[str] = Counter()
    review_statuses: Counter[str] = Counter()
    statement_ids: Counter[str] = Counter()
    reference_nodes: set[str] = set()
    record_count = 0
    source_reference_rows = 0
    assertions_with_references = 0
    non_ascii_assertions = 0
    retrieved_at: set[str] = set()
    source_sets: set[tuple[str, str, str, str, str]] = set()
    backbones: set[tuple[str, str]] = set()

    with open_vernacular_jsonl(file_path) as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            record_count += 1

            language_tag = record["language"]["bcp47"]
            language_tags[language_tag] += 1
            primary_languages[language_tag.split("-")[0]] += 1
            script = _explicit_script_subtag(language_tag)
            if script:
                explicit_scripts[script] += 1
            region = _explicit_region_subtag(language_tag)
            if region:
                explicit_regions[region] += 1

            taxon_ref = record["taxon_ref"]
            taxon_key = (
                taxon_ref["provider"],
                taxon_ref["dataset_release"],
                taxon_ref["taxon_id"],
            )
            taxa[taxon_key] += 1
            backbones.add((taxon_ref["provider"], taxon_ref["dataset_release"]))
            evidence_classes[record["evidence_class"]] += 1
            review_statuses[record["review_status"]] += 1

            if any(ord(character) > 127 for character in record["name"]["verbatim"]):
                non_ascii_assertions += 1

            provenance = record["provenance"]
            statement_id = provenance.get("source_statement_id")
            if isinstance(statement_id, str) and statement_id:
                statement_ids[statement_id] += 1
            retrieved_at.add(provenance["retrieved_at"])
            source_sets.add((
                provenance["provider"],
                provenance["dataset"],
                provenance.get("dataset_release", ""),
                provenance["license"],
                provenance["license_url"],
            ))

            references = provenance.get("source_references", [])
            if references:
                assertions_with_references += 1
            source_reference_rows += len(references)
            for reference in references:
                reference_node_id = reference.get("reference_node_id")
                if isinstance(reference_node_id, str) and reference_node_id:
                    reference_nodes.add(reference_node_id)

    if record_count == 0:
        raise ValueError("Cannot build a coverage report from an empty JSONL file")

    # The streaming validator rejects duplicate assertion and statement IDs.
    report = {
        "report_schema_version": REPORT_SCHEMA_VERSION,
        "dataset": (
            "Wikidata P1843 vernacular-name assertions"
            if len(source_sets) == 1 and next(iter(source_sets))[0] == "Wikidata"
            else "Multi-source vernacular-name assertions" if len(source_sets) > 1
            else f"{next(iter(source_sets))[0]} vernacular-name assertions"
        ),
        "retrieved_at": sorted(retrieved_at),
        "source_sets": [
            {
                "provider": provider,
                "dataset": dataset,
                **({"dataset_release": dataset_release} if dataset_release and provider != "Wikidata" else {}),
                "license": license_name,
                "license_url": license_url,
            }
            for provider, dataset, dataset_release, license_name, license_url in sorted(source_sets)
        ],
        "taxonomic_backbones": [
            {"provider": provider, "dataset_release": release}
            for provider, release in sorted(backbones)
        ],
        "metrics": {
            "assertion_count": record_count,
            "taxa_with_assertions": len(taxa),
            "language_tag_count": len(language_tags),
            "primary_language_subtag_count": len(primary_languages),
            "explicit_region_subtag_count": sum(explicit_regions.values()),
            "assertions_with_references": assertions_with_references,
            "reference_row_count": source_reference_rows,
            "unique_reference_node_count": len(reference_nodes),
            "non_ascii_name_assertion_count": non_ascii_assertions,
            "duplicate_assertion_id_count": 0,
            "multi_mapped_statement_count": sum(
                1 for count in statement_ids.values() if count > 1
            ),
        },
        "language_tag_counts": dict(sorted(language_tags.items())),
        "primary_language_counts": dict(sorted(primary_languages.items())),
        "explicit_script_subtag_counts": dict(sorted(explicit_scripts.items())),
        "explicit_region_subtag_counts": dict(sorted(explicit_regions.items())),
        "taxon_assertion_counts": {
            (
                taxon_id if len(source_sets) == 1
                else f"{provider}|{release}|{taxon_id}"
            ): count
            for (provider, release, taxon_id), count in sorted(taxa.items())
        },
        "evidence_class_counts": dict(sorted(evidence_classes.items())),
        "review_status_counts": dict(sorted(review_statuses.items())),
        "limitations": COVERAGE_LIMITATIONS.copy() + (
            [
                "Unique reference-node counts include only source-provided node identifiers; citation strings and URLs without node IDs are not counted as nodes.",
                "Taxon identifiers are counted within their provider and dataset release; no cross-provider crosswalk is inferred.",
            ] if len(source_sets) > 1 or any(item[0] != "Wikidata" for item in source_sets) else []
        ),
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
