"""Taxonomy-aware coverage analysis for WFO-linked vernacular assertions."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from leafy_open_knowledge.validator import (
    validate_vernacular_jsonl_file,
    validate_vernacular_taxonomy_coverage_report,
)

REPORT_SCHEMA_VERSION = "1.0.0"

LIMITATIONS = [
    "For partial harvests, the queried identifier scope is a deterministic lexicographic prefix rather than a random sample.",
    "Family assignment follows only the pinned WFO parent hierarchy; no cross-provider taxonomy reconciliation is performed.",
    "WFO name usages without an accepted or synonym relationship, and usages without a family ancestor, remain unclassified.",
    "Counts describe WFO name usages and source assertions, not unique species or independently verified vernacular names.",
    "Wikidata community claims are not a representative survey of all vernacular names.",
    "Wikidata P1843 assertions remain community-contributed and pending independent review.",
    "No language, script, region or community context is inferred when absent from source data.",
]


def _decode_metadata(value: str) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def _load_scope(connection: sqlite3.Connection, prefix_count: int) -> dict[str, tuple[str, str | None, str]]:
    """Reproduce the exact WFO identifier universe and ordering used by the importer."""
    query = """
        WITH candidates AS (
            SELECT t.id AS wfo_id, 'accepted' AS relation_status,
                   t.id AS accepted_taxon_id, n.rank AS rank, 2 AS priority
            FROM taxa t JOIN names n ON n.id = t.name_id
            UNION ALL
            SELECT s.name_id AS wfo_id, 'synonym' AS relation_status,
                   s.taxon_id AS accepted_taxon_id, n.rank AS rank, 1 AS priority
            FROM synonyms s JOIN names n ON n.id = s.name_id
            UNION ALL
            SELECT n.id AS wfo_id, 'unlinked' AS relation_status,
                   NULL AS accepted_taxon_id, n.rank AS rank, 0 AS priority
            FROM names n
            WHERE NOT EXISTS (SELECT 1 FROM taxa t WHERE t.name_id = n.id)
              AND NOT EXISTS (SELECT 1 FROM synonyms s WHERE s.name_id = n.id)
        ),
        ranked AS (
            SELECT wfo_id, relation_status, accepted_taxon_id, rank,
                   ROW_NUMBER() OVER (
                       PARTITION BY wfo_id ORDER BY priority DESC
                   ) AS row_number
            FROM candidates
        )
        SELECT wfo_id, relation_status, accepted_taxon_id, rank
        FROM ranked
        WHERE row_number = 1
        ORDER BY wfo_id
        LIMIT ?
    """
    rows = connection.execute(query, (prefix_count,)).fetchall()
    if len(rows) != prefix_count:
        raise ValueError(
            f"Requested prefix of {prefix_count} WFO identifiers, "
            f"but the database contains only {len(rows)}."
        )
    return {
        str(wfo_id): (str(status), str(accepted_id) if accepted_id else None, str(rank))
        for wfo_id, status, accepted_id, rank in rows
    }


def _build_family_index(connection: sqlite3.Connection) -> dict[str, tuple[str, str] | None]:
    """Resolve each accepted WFO taxon to its nearest family ancestor."""
    taxa = {
        str(taxon_id): (str(parent_id) if parent_id else None, str(rank), str(name))
        for taxon_id, parent_id, rank, name in connection.execute(
            """
            SELECT t.id, t.parent_id, n.rank, n.scientific_name
            FROM taxa t JOIN names n ON n.id = t.name_id
            """
        )
    }
    cache: dict[str, tuple[str, str] | None] = {}

    for taxon_id in taxa:
        if taxon_id in cache:
            continue
        path: list[str] = []
        seen: set[str] = set()
        current: str | None = taxon_id
        family: tuple[str, str] | None = None

        while current:
            if current in cache:
                family = cache[current]
                break
            if current in seen:
                raise ValueError(f"Cycle detected in WFO parent hierarchy at {current!r}.")
            seen.add(current)
            node = taxa.get(current)
            if node is None:
                break
            parent_id, rank, scientific_name = node
            if rank.casefold() == "family":
                family = (current, scientific_name)
                cache[current] = family
                break
            path.append(current)
            current = parent_id

        for item in path:
            cache[item] = family

    return cache


def build_vernacular_taxonomy_coverage_report(
    vernacular_path: str | Path,
    database_path: str | Path,
    *,
    manifest_path: str | Path,
) -> dict[str, Any]:
    """Measure assertions against the exact prefix recorded by a v2 state or completed report."""
    source_path = Path(vernacular_path)
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if manifest.get("state_schema_version") == 2:
        output_name = str(manifest.get("output_name", ""))
        if source_path.name != output_name + ".partial":
            raise ValueError("The JSONL path does not match the output recorded in harvest state.")
        if Path(manifest_path).name != output_name + ".state.json":
            raise ValueError("The manifest path does not match the v2 harvest state name.")
        batch_size = int(manifest.get("batch_size", 0))
        next_batch_index = int(manifest.get("next_batch_index", -1))
        counts = manifest.get("counts", {})
        scope_prefix_count = next_batch_index * batch_size
        if batch_size < 1 or next_batch_index < 1 or counts.get("batches_completed") != next_batch_index:
            raise ValueError("Harvest state contains inconsistent batch progress.")
        if source_path.stat().st_size != int(manifest.get("output_bytes", -1)):
            raise ValueError("JSONL size does not match the last durable harvest checkpoint.")
        expected_release = str(manifest.get("release", "unknown"))
        expected_assertions = int(counts.get("assertions", -1))
        harvest = {
            "manifest_type": "resumable_state_v2",
            "batch_size": batch_size,
            "batches_completed": next_batch_index,
            "harvest_started_at": manifest.get("harvest_started_at"),
            "first_batch_retrieved_at": manifest.get("first_batch_retrieved_at"),
            "last_batch_retrieved_at": manifest.get("last_batch_retrieved_at"),
        }
    elif manifest.get("status") == "complete":
        output_name = str(manifest.get("output", ""))
        if source_path.name != output_name:
            raise ValueError("The JSONL path does not match the completed harvest report.")
        if Path(manifest_path).name != output_name + ".report.json":
            raise ValueError("The manifest path does not match the completed harvest report name.")
        if int(manifest.get("batches_completed", -1)) != int(manifest.get("batches_planned", -2)):
            raise ValueError("Completed harvest report has incomplete batch progress.")
        scope_prefix_count = int(manifest.get("wfo_name_usages_available", 0))
        if scope_prefix_count < 1:
            raise ValueError("Completed harvest report has no WFO identifier scope.")
        expected_release = str(manifest.get("taxonomic_backbone_release", "unknown"))
        expected_assertions = int(manifest.get("assertion_count", -1))
        harvest = {
            "manifest_type": "completed_harvest_report",
            "batch_size": manifest.get("batch_size") if isinstance(manifest.get("batch_size"), int) else None,
            "batches_completed": int(manifest.get("batches_completed", 0)),
            "harvest_started_at": manifest.get("harvest_started_at"),
            "first_batch_retrieved_at": manifest.get("first_batch_retrieved_at"),
            "last_batch_retrieved_at": manifest.get("last_batch_retrieved_at"),
        }
        counts = {"assertions": expected_assertions}
    else:
        raise ValueError("Expected a v2 resumable state or a completed Wikidata harvest report.")
    if scope_prefix_count < 1:
        raise ValueError("Harvest manifest contains an empty WFO identifier scope.")
    if not all(
        isinstance(harvest.get(key), str) and harvest[key]
        for key in ("harvest_started_at", "first_batch_retrieved_at", "last_batch_retrieved_at")
    ):
        raise ValueError("Harvest manifest is missing required UTC retrieval timestamps.")

    errors = validate_vernacular_jsonl_file(source_path)
    if errors:
        raise ValueError("Invalid vernacular JSONL:\n" + "\n".join(errors[:20]))

    database = Path(database_path)
    connection = sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)
    try:
        metadata = {
            str(key): _decode_metadata(str(value))
            for key, value in connection.execute("SELECT key, value FROM dataset_metadata")
        }
        release = str(metadata.get("release", "unknown"))
        if expected_release != release:
            raise ValueError("Harvest manifest release does not match the WFO database.")
        available_wfo_ids = _count_wfo_ids(connection)
        scope_is_complete = scope_prefix_count == available_wfo_ids
        if int(manifest.get("wfo_name_usages_available", -1)) != available_wfo_ids:
            raise ValueError("Harvest manifest WFO identifier count does not match the database.")
        if scope_prefix_count > available_wfo_ids:
            raise ValueError("Harvest manifest prefix exceeds the WFO identifier universe.")
        scope = _load_scope(connection, scope_prefix_count)
        family_index = _build_family_index(connection)
    finally:
        connection.close()

    scope_family: Counter[tuple[str, str]] = Counter()
    scope_rank: Counter[str] = Counter()
    scope_relation: Counter[str] = Counter()
    scope_metadata: dict[str, tuple[tuple[str, str] | None, str, str]] = {}

    for wfo_id, (relation, accepted_id, rank) in scope.items():
        target_id = wfo_id if relation == "accepted" else accepted_id if relation == "synonym" else None
        family = family_index.get(target_id) if target_id else None
        scope_metadata[wfo_id] = (family, rank, relation)
        scope_rank[rank] += 1
        scope_relation[relation] += 1
        if family:
            scope_family[family] += 1

    family_asserted_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    family_assertions: Counter[tuple[str, str]] = Counter()
    rank_asserted_ids: dict[str, set[str]] = defaultdict(set)
    rank_assertions: Counter[str] = Counter()
    language_family_ids: dict[tuple[str, tuple[str, str]], set[str]] = defaultdict(set)
    language_family_assertions: Counter[tuple[str, tuple[str, str]]] = Counter()
    assertion_relations: Counter[str] = Counter()
    asserted_ids: set[str] = set()
    asserted_without_family: set[str] = set()
    assertion_count = 0

    with Path(vernacular_path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            taxon_ref = record["taxon_ref"]
            if taxon_ref.get("provider") != "World Flora Online":
                raise ValueError(f"Line {line_number}: expected World Flora Online taxon_ref.")
            if str(taxon_ref.get("dataset_release")) != release:
                raise ValueError(f"Line {line_number}: WFO release does not match the database.")
            wfo_id = str(taxon_ref["taxon_id"])
            if wfo_id not in scope_metadata:
                raise ValueError(f"Line {line_number}: WFO identifier {wfo_id!r} is outside the queried prefix.")

            family, rank, relation = scope_metadata[wfo_id]
            supplied_relation = taxon_ref.get("relation_status")
            if supplied_relation is not None and supplied_relation != relation:
                raise ValueError(f"Line {line_number}: relation status disagrees with the WFO database.")

            assertion_count += 1
            asserted_ids.add(wfo_id)
            assertion_relations[relation] += 1
            rank_asserted_ids[rank].add(wfo_id)
            rank_assertions[rank] += 1
            language_tag = str(record["language"].get("bcp47", "undetermined"))
            if family:
                family_asserted_ids[family].add(wfo_id)
                family_assertions[family] += 1
                language_family_ids[(language_tag, family)].add(wfo_id)
                language_family_assertions[(language_tag, family)] += 1
            else:
                asserted_without_family.add(wfo_id)

    if assertion_count != expected_assertions:
        raise ValueError("Validated JSONL assertion count does not match the harvest manifest.")

    family_counts = []
    for family, queried_count in sorted(scope_family.items(), key=lambda item: item[0][1].casefold()):
        asserted_count = len(family_asserted_ids.get(family, set()))
        family_counts.append({
            "family_taxon_id": family[0],
            "family_name": family[1],
            "queried_wfo_name_usage_count": queried_count,
            "asserted_wfo_name_usage_count": asserted_count,
            "assertion_count": family_assertions[family],
            "coverage_pct": round(100 * asserted_count / queried_count, 4),
        })

    rank_counts = []
    for rank, queried_count in sorted(scope_rank.items()):
        asserted_count = len(rank_asserted_ids.get(rank, set()))
        rank_counts.append({
            "rank": rank,
            "queried_wfo_name_usage_count": queried_count,
            "asserted_wfo_name_usage_count": asserted_count,
            "assertion_count": rank_assertions[rank],
            "coverage_pct": round(100 * asserted_count / queried_count, 4),
        })

    language_family_counts = []
    for (language_tag, family), ids in sorted(
        language_family_ids.items(),
        key=lambda item: (item[0][0], item[0][1][1].casefold(), item[0][1][0]),
    ):
        language_family_counts.append({
            "language_tag": language_tag,
            "family_taxon_id": family[0],
            "family_name": family[1],
            "asserted_wfo_name_usage_count": len(ids),
            "assertion_count": language_family_assertions[(language_tag, family)],
        })

    mapped_scope_count = sum(scope_family.values())
    asserted_with_family_count = sum(len(ids) for ids in family_asserted_ids.values())
    metrics = {
        "assertion_count": assertion_count,
        "wfo_name_usage_scope_count": len(scope),
        "unique_wfo_name_usages_with_assertions": len(asserted_ids),
        "assertion_coverage_pct_of_scope": round(100 * len(asserted_ids) / len(scope), 4),
        "family_mapped_scope_count": mapped_scope_count,
        "family_unmapped_scope_count": len(scope) - mapped_scope_count,
        "unique_asserted_name_usages_with_family": asserted_with_family_count,
        "assertion_coverage_pct_of_family_mapped_scope": (
            round(100 * asserted_with_family_count / mapped_scope_count, 4)
            if mapped_scope_count else 0.0
        ),
        "asserted_name_usages_without_family": len(asserted_without_family),
        "family_count_in_scope": len(scope_family),
        "family_count_with_assertions": len(family_asserted_ids),
        "rank_count_in_scope": len(scope_rank),
        "language_family_pair_count": len(language_family_ids),
    }

    report = {
        "report_schema_version": REPORT_SCHEMA_VERSION,
        "dataset": "Wikidata P1843 vernacular-name assertions linked to WFO",
        "source": {
            "provider": "Wikidata",
            "dataset": "Wikidata structured data",
            "license": "CC0 1.0 Universal",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        },
        "taxonomic_backbone": {"provider": "World Flora Online", "dataset_release": release},
        "harvest": harvest,
        "scope": {
            "selection_method": "lexicographic_prefix_of_importer_wfo_ids",
            "queried_wfo_name_usages": len(scope),
            "first_wfo_id": next(iter(scope)),
            "last_wfo_id": next(reversed(scope)),
        },
        "metrics": metrics,
        "relation_status_scope_counts": dict(sorted(scope_relation.items())),
        "relation_status_assertion_counts": dict(sorted(assertion_relations.items())),
        "family_counts": family_counts,
        "rank_counts": rank_counts,
        "language_family_counts": language_family_counts,
        "limitations": (
            [
                "The harvest covers every WFO name-usage identifier in the pinned release; Wikidata claims remain community-maintained and may be incomplete or source-biased."
            ] + LIMITATIONS[1:]
            if scope_is_complete else LIMITATIONS.copy()
        ),
    }
    errors = validate_vernacular_taxonomy_coverage_report(report)
    if errors:
        raise ValueError("Generated taxonomy coverage report failed validation: " + "; ".join(errors))
    return report


def write_vernacular_taxonomy_coverage_report(
    report: dict[str, Any], output_path: str | Path
) -> Path:
    """Validate and atomically write a taxonomy-aware coverage report."""
    from leafy_open_knowledge.validator import validate_vernacular_taxonomy_coverage_report

    errors = validate_vernacular_taxonomy_coverage_report(report)
    if errors:
        raise ValueError("Invalid taxonomy coverage report: " + "; ".join(errors))
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=destination.parent,
            prefix=destination.name + ".", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, ensure_ascii=False, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return destination


def _count_wfo_ids(connection: sqlite3.Connection) -> int:
    """Count the distinct identifier universe used by the Wikidata importer."""
    query = """
        SELECT COUNT(*) FROM (
            SELECT t.id AS wfo_id FROM taxa t
            UNION
            SELECT s.name_id AS wfo_id FROM synonyms s
            UNION
            SELECT n.id AS wfo_id FROM names n
            WHERE NOT EXISTS (SELECT 1 FROM taxa t WHERE t.name_id = n.id)
              AND NOT EXISTS (SELECT 1 FROM synonyms s WHERE s.name_id = n.id)
        )
    """
    return int(connection.execute(query).fetchone()[0])
