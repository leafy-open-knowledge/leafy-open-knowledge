"""JSON Schema validation for observations and taxon reference corpora."""

from __future__ import annotations

import gzip
import json
from importlib.resources import files
from pathlib import Path
from typing import Any, TextIO

from jsonschema import Draft202012Validator, FormatChecker


def open_vernacular_jsonl(path: str | Path) -> TextIO:
    """Open UTF-8 vernacular JSONL, transparently supporting gzip by suffix."""
    file_path = Path(path)
    if file_path.suffix.lower() == ".gz":
        return gzip.open(file_path, "rt", encoding="utf-8", newline="")
    return file_path.open("r", encoding="utf-8", newline="")


def schema_path() -> Path:
    """Return the packaged v1 observation schema path."""
    return Path(str(files("leafy_open_knowledge").joinpath("schemas/v1/observation.schema.json")))


def taxon_corpus_schema_path() -> Path:
    """Return the packaged v1 taxon corpus schema path."""
    return Path(str(files("leafy_open_knowledge").joinpath("schemas/v1/taxon-corpus.schema.json")))


def load_schema() -> dict[str, Any]:
    """Load the packaged observation schema."""
    with schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_taxon_corpus_schema() -> dict[str, Any]:
    """Load the packaged taxon corpus schema."""
    with taxon_corpus_schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def taxon_crosswalk_review_schema_path() -> Path:
    """Return the packaged v1 taxon crosswalk review schema path."""
    return Path(
        str(files("leafy_open_knowledge").joinpath("schemas/v1/taxon-crosswalk-review.schema.json"))
    )


def load_taxon_crosswalk_review_schema() -> dict[str, Any]:
    """Load the packaged taxon crosswalk review schema."""
    with taxon_crosswalk_review_schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def vernacular_name_schema_path() -> Path:
    """Return the packaged v1 vernacular-name schema path."""
    return Path(str(files("leafy_open_knowledge").joinpath("schemas/v1/vernacular-name.schema.json")))


def load_vernacular_name_schema() -> dict[str, Any]:
    """Load the packaged vernacular-name assertion schema."""
    with vernacular_name_schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def vernacular_coverage_schema_path() -> Path:
    """Return the packaged v1 vernacular coverage report schema path."""
    return Path(
        str(files("leafy_open_knowledge").joinpath("schemas/v1/vernacular-coverage-report.schema.json"))
    )


def load_vernacular_coverage_schema() -> dict[str, Any]:
    """Load the packaged vernacular coverage report schema."""
    with vernacular_coverage_schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _format_errors(record: Any, schema: dict[str, Any]) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(record), key=lambda error: list(map(str, error.absolute_path)))
    return [
        f"{'/'.join(map(str, error.absolute_path)) or '<root>'}: {error.message}"
        for error in errors
    ]


def validate_record(record: Any) -> list[str]:
    """Return observation validation errors; an empty list means valid."""
    return _format_errors(record, load_schema())


def validate_taxon_crosswalk_review(record: Any) -> list[str]:
    """Validate a taxon crosswalk review and its independent-review invariants."""
    errors = _format_errors(record, load_taxon_crosswalk_review_schema())
    if errors:
        return errors

    source_keys = {
        (source["provider"], source["dataset_release"], source["taxon_id"])
        for source in record["source_records"]
    }
    if len(source_keys) != len(record["source_records"]):
        errors.append("source_records: duplicate provider, dataset_release and taxon_id tuple")
    if len({source["provider"] for source in record["source_records"]}) < 2:
        errors.append("source_records: at least two distinct providers are required for a crosswalk review")

    def check_direction(direction: dict[str, Any], location: str) -> None:
        source_key = (
            direction["source_provider"],
            direction["source_dataset_release"],
            direction["source_taxon_id"],
        )
        target_key = (
            direction["target_provider"],
            direction["target_dataset_release"],
            direction["target_taxon_id"],
        )
        if source_key not in source_keys:
            errors.append(f"{location}: source endpoint is not present in source_records")
        if target_key not in source_keys:
            errors.append(f"{location}: target endpoint is not present in source_records")
        if source_key == target_key:
            errors.append(f"{location}: source and target endpoints must be different")

    first = record["first_review"]
    first_direction = first.get("relationship_direction")
    if first_direction is not None:
        check_direction(first_direction, "first_review/relationship_direction")

    second = record.get("second_review")
    adjudication = record.get("adjudication")
    if second is None:
        if adjudication is not None:
            errors.append("adjudication: cannot be supplied without a second_review")
        return errors

    if first["reviewer_id"] == second["reviewer_id"]:
        errors.append("second_review/reviewer_id: must identify a reviewer independent from first_review")

    second_direction = second.get("relationship_direction")
    if second_direction is not None:
        check_direction(second_direction, "second_review/relationship_direction")

    first_signature = (first["decision"], first_direction)
    second_signature = (second["decision"], second_direction)
    disagreement = first_signature != second_signature

    if disagreement and adjudication is None:
        errors.append("adjudication: required when the two independent reviews disagree")
    elif not disagreement and adjudication is not None and adjudication["status"] != "not_required":
        errors.append("adjudication/status: must be not_required when both independent reviews agree")
    elif disagreement and adjudication is not None and adjudication["status"] == "not_required":
        errors.append("adjudication/status: cannot be not_required while independent reviews disagree")

    if adjudication is not None:
        adjudicator_id = adjudication.get("adjudicator_id")
        if adjudicator_id is not None and adjudicator_id in {first["reviewer_id"], second["reviewer_id"]}:
            errors.append("adjudication/adjudicator_id: must identify a reviewer independent from both prior reviewers")

    if adjudication is not None and adjudication["status"] == "resolved":
        adjudication_direction = adjudication.get("relationship_direction")
        if adjudication_direction is not None:
            check_direction(adjudication_direction, "adjudication/relationship_direction")

    return errors


def validate_taxon_crosswalk_review_file(path: str | Path) -> list[str]:
    """Load and validate one JSON taxon crosswalk review record."""
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [f"{file_path}: {error}"]
    return validate_taxon_crosswalk_review(record)


def validate_taxon_corpus(record: Any) -> list[str]:
    """Validate a taxon corpus structurally and check cross-field provenance invariants."""
    errors = _format_errors(record, load_taxon_corpus_schema())
    if errors:
        return errors

    source = record["source"]
    dataset_key = source["dataset_key"]
    seen_ids: set[str] = set()
    seen_names: set[str] = set()

    for index, taxon in enumerate(record["records"]):
        prefix = f"records/{index}"
        taxon_id = taxon["taxon_id"]
        if taxon_id in seen_ids:
            errors.append(f"{prefix}/taxon_id: duplicate identifier {taxon_id!r}")
        seen_ids.add(taxon_id)

        scientific_name = taxon["scientific_name"]
        if scientific_name in seen_names:
            errors.append(f"{prefix}/scientific_name: duplicate accepted name {scientific_name!r}")
        seen_names.add(scientific_name)

        expected_record_id = f"col:{dataset_key}:{taxon_id}"
        if taxon["record_id"] != expected_record_id:
            errors.append(f"{prefix}/record_id: expected {expected_record_id!r}")

        expected_api_url = (
            f"https://api.checklistbank.org/dataset/{dataset_key}/taxon/{taxon_id}"
        )
        if taxon["source_record_url"] != expected_api_url:
            errors.append(f"{prefix}/source_record_url: does not match dataset and taxon identifiers")

        expected_page_url = f"https://www.catalogueoflife.org/data/taxon/{taxon_id}"
        if taxon["taxon_page_url"] != expected_page_url:
            errors.append(f"{prefix}/taxon_page_url: does not match the taxon identifier")

        classification = taxon["classification"]
        terminal = classification[-1]
        for field, expected in (
            ("id", taxon_id),
            ("name", scientific_name),
            ("rank", taxon["rank"]),
            ("status", taxon["taxonomic_status"]),
        ):
            if terminal.get(field) != expected:
                errors.append(f"{prefix}/classification: terminal {field} does not match taxon record")

        ranks = {item["rank"] for item in classification}
        if "kingdom" not in ranks or "family" not in ranks or "genus" not in ranks:
            errors.append(f"{prefix}/classification: kingdom, family and genus are required")

    return errors


def validate_file(path: str | Path) -> list[str]:
    """Load and validate a JSON observation file, returning readable errors."""
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        return [f"{file_path}: {error}"]
    return validate_record(record)


def validate_taxon_corpus_file(path: str | Path) -> list[str]:
    """Load and validate a JSON taxon corpus file, returning readable errors."""
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        return [f"{file_path}: {error}"]
    return validate_taxon_corpus(record)


def validate_vernacular_name(record: Any) -> list[str]:
    """Validate one source-attributed vernacular-name assertion."""
    return _format_errors(record, load_vernacular_name_schema())


def validate_vernacular_coverage_report(record: Any) -> list[str]:
    """Validate one machine-readable vernacular coverage report."""
    return _format_errors(record, load_vernacular_coverage_schema())


def validate_vernacular_coverage_report_file(path: str | Path) -> list[str]:
    """Load and validate a JSON vernacular coverage report."""
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        return [f"{file_path}: {error}"]
    return validate_vernacular_coverage_report(record)


def validate_vernacular_jsonl_file(path: str | Path) -> list[str]:
    """Validate JSONL assertions and reject duplicate mapping-assertion identifiers."""
    file_path = Path(path)
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_statement_taxon_mappings: set[tuple[str, str]] = set()
    # Compile the schema once per file. Re-reading and recompiling it for every
    # JSONL row makes large, otherwise streaming harvests needlessly expensive.
    validator = Draft202012Validator(
        load_vernacular_name_schema(), format_checker=FormatChecker()
    )
    try:
        with open_vernacular_jsonl(file_path) as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    errors.append(f"{file_path}:{line_number}: invalid JSON: {error}")
                    continue
                schema_errors = sorted(
                    validator.iter_errors(record),
                    key=lambda error: list(map(str, error.absolute_path)),
                )
                for error in schema_errors:
                    location = "/".join(map(str, error.absolute_path)) or "<root>"
                    errors.append(f"{file_path}:{line_number}: {location}: {error.message}")
                if isinstance(record, dict):
                    assertion_id = record.get("assertion_id")
                    if isinstance(assertion_id, str):
                        if assertion_id in seen_ids:
                            errors.append(
                                f"{file_path}:{line_number}: duplicate assertion_id {assertion_id!r}"
                            )
                        seen_ids.add(assertion_id)
                    provenance = record.get("provenance")
                    taxon_ref = record.get("taxon_ref")
                    if isinstance(provenance, dict) and isinstance(taxon_ref, dict):
                        statement_id = provenance.get("source_statement_id")
                        taxon_id = taxon_ref.get("taxon_id")
                        if isinstance(statement_id, str) and isinstance(taxon_id, str):
                            mapping_key = (statement_id, taxon_id)
                            if mapping_key in seen_statement_taxon_mappings:
                                errors.append(
                                    f"{file_path}:{line_number}: duplicate statement-to-taxon mapping "
                                    f"{statement_id!r} / {taxon_id!r}"
                                )
                            seen_statement_taxon_mappings.add(mapping_key)
    except OSError as error:
        return [f"{file_path}: {error}"]
    return errors


def vernacular_taxonomy_coverage_schema_path() -> Path:
    """Return the packaged v1 taxonomy-aware vernacular coverage schema path."""
    return Path(
        str(files("leafy_open_knowledge").joinpath("schemas/v1/vernacular-taxonomy-coverage-report.schema.json"))
    )


def load_vernacular_taxonomy_coverage_schema() -> dict[str, Any]:
    """Load the packaged taxonomy-aware vernacular coverage report schema."""
    with vernacular_taxonomy_coverage_schema_path().open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_vernacular_taxonomy_coverage_report(record: Any) -> list[str]:
    """Validate one machine-readable taxonomy-aware vernacular coverage report."""
    return _format_errors(record, load_vernacular_taxonomy_coverage_schema())


def validate_vernacular_taxonomy_coverage_report_file(path: str | Path) -> list[str]:
    """Load and validate a taxonomy-aware vernacular coverage report JSON file."""
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        return [f"{file_path}: {error}"]
    return validate_vernacular_taxonomy_coverage_report(record)
