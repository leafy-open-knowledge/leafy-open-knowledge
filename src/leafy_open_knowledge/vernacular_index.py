"""Build and query a local SQLite index of sourced vernacular-name assertions."""

from __future__ import annotations

import gzip
import hashlib
from collections import Counter, defaultdict
import json
import os
import re
import sqlite3
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

from jsonschema import Draft202012Validator, FormatChecker

from leafy_open_knowledge.validator import load_vernacular_name_schema


_INDEX_SCHEMA_VERSION = 2
_INSERT_SQL = """
INSERT INTO assertions (
    assertion_id, name_verbatim, name_key, is_preferred, language_tag, language_status,
    script, region, geographic_scope_json, dataset_scope_json, usage_type, evidence_class,
    review_status, taxon_id, accepted_taxon_id, relation_status,
    scientific_name_at_source, taxon_provider, taxon_release, match_method,
    match_confidence, source_provider, source_dataset, source_release,
    source_record_id, source_url, source_citation, source_references_json,
    source_statement_id, source_statement_rank, retrieved_at, license, license_url, attribution
) VALUES (
    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?, ?, ?, ?
)
"""


def _normalise_name(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def _open_jsonl(path: Path) -> TextIO:
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open("r", encoding="utf-8", newline="")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_vernacular_index(
    input_path: str | Path,
    output_path: str | Path,
    *,
    batch_size: int = 2_000,
) -> dict[str, Any]:
    """Validate and atomically build a read-only searchable SQLite index.

    The source JSONL or gzip JSONL remains the canonical data. This database is
    a derived local search index and never changes assertion evidence or status.
    Existing output databases are never overwritten.
    """
    source = Path(input_path).expanduser().resolve()
    destination = Path(output_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if source == destination:
        raise ValueError("The index output must not overwrite the source JSONL.")
    if destination.exists():
        raise FileExistsError(destination)
    if not 1 <= batch_size <= 50_000:
        raise ValueError("Batch size must be between 1 and 50000.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    connection: sqlite3.Connection | None = None
    schema_validator = Draft202012Validator(
        load_vernacular_name_schema(),
        format_checker=FormatChecker(),
    )
    source_sha256 = _sha256_file(source)
    assertion_ids: set[str] = set()
    statement_taxon_pairs: set[tuple[str, str]] = set()
    language_tags: set[str] = set()
    taxon_references: set[tuple[str, str, str]] = set()
    taxon_ids_by_source: dict[tuple[str, str], set[str]] = defaultdict(set)
    source_counts: Counter[tuple[Any, ...]] = Counter()
    evidence_counts: Counter[str] = Counter()
    review_counts: Counter[str] = Counter()
    unknown_language_count = 0
    assertion_count = 0
    batch: list[tuple[Any, ...]] = []

    try:
        with tempfile.NamedTemporaryFile(
            prefix=destination.name + ".",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as handle:
            temporary = Path(handle.name)

        connection = sqlite3.connect(temporary)
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA temp_store=MEMORY")
        connection.execute(f"PRAGMA user_version={_INDEX_SCHEMA_VERSION}")
        connection.executescript(
            """
            CREATE TABLE assertions (
                assertion_id TEXT PRIMARY KEY,
                name_verbatim TEXT NOT NULL,
                name_key TEXT NOT NULL COLLATE NOCASE,
                is_preferred INTEGER,
                language_tag TEXT,
                language_status TEXT NOT NULL,
                script TEXT,
                region TEXT,
                geographic_scope_json TEXT NOT NULL,
                dataset_scope_json TEXT NOT NULL,
                usage_type TEXT NOT NULL,
                evidence_class TEXT NOT NULL,
                review_status TEXT NOT NULL,
                taxon_id TEXT NOT NULL,
                accepted_taxon_id TEXT,
                relation_status TEXT NOT NULL,
                scientific_name_at_source TEXT,
                taxon_provider TEXT NOT NULL,
                taxon_release TEXT NOT NULL,
                match_method TEXT,
                match_confidence REAL,
                source_provider TEXT NOT NULL,
                source_dataset TEXT NOT NULL,
                source_release TEXT,
                source_record_id TEXT NOT NULL,
                source_url TEXT,
                source_citation TEXT,
                source_references_json TEXT NOT NULL,
                source_statement_id TEXT,
                source_statement_rank TEXT,
                retrieved_at TEXT NOT NULL,
                license TEXT NOT NULL,
                license_url TEXT,
                attribution TEXT
            );
            CREATE TABLE metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

        def flush_batch() -> None:
            if batch:
                connection.executemany(_INSERT_SQL, batch)
                batch.clear()

        with _open_jsonl(source) as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"{source}:{line_number}: invalid JSON: {error}") from error

                errors = sorted(
                    schema_validator.iter_errors(record),
                    key=lambda error: list(map(str, error.absolute_path)),
                )
                if errors:
                    first = errors[0]
                    location = "/".join(map(str, first.absolute_path)) or "<root>"
                    raise ValueError(
                        f"{source}:{line_number}: {location}: {first.message}"
                    )

                assertion_id = record["assertion_id"]
                if assertion_id in assertion_ids:
                    raise ValueError(
                        f"{source}:{line_number}: duplicate assertion_id {assertion_id!r}"
                    )
                assertion_ids.add(assertion_id)

                taxon_ref = record["taxon_ref"]
                provenance = record["provenance"]
                statement_id = provenance.get("source_statement_id")
                taxon_id = taxon_ref["taxon_id"]
                if isinstance(statement_id, str):
                    mapping = (statement_id, taxon_id)
                    if mapping in statement_taxon_pairs:
                        raise ValueError(
                            f"{source}:{line_number}: duplicate statement-to-taxon mapping "
                            f"{statement_id!r} / {taxon_id!r}"
                        )
                    statement_taxon_pairs.add(mapping)

                language = record["language"]
                language_tag = language.get("bcp47")
                if language_tag:
                    language_tags.add(language_tag)
                else:
                    unknown_language_count += 1

                name = record["name"]["verbatim"]
                is_preferred = record["name"].get("is_preferred")
                match = record.get("taxon_match", {})
                source_references = provenance.get("source_references", [])
                dataset_scope = provenance.get("dataset_scope", [])
                taxon_provider = taxon_ref["provider"]
                taxon_release = taxon_ref["dataset_release"]
                source_key = (
                    provenance["provider"], provenance["dataset"],
                    provenance.get("dataset_release", ""), provenance["license"],
                    provenance.get("license_url", ""), provenance.get("attribution", ""),
                    tuple(dataset_scope),
                )
                source_counts[source_key] += 1
                taxon_references.add((taxon_provider, taxon_release, taxon_id))
                taxon_ids_by_source[(taxon_provider, taxon_release)].add(taxon_id)
                evidence_counts[record["evidence_class"]] += 1
                review_counts[record["review_status"]] += 1
                batch.append((
                    assertion_id,
                    name,
                    _normalise_name(name),
                    None if is_preferred is None else int(is_preferred),
                    language_tag,
                    language["tag_status"],
                    language.get("script"),
                    language.get("region"),
                    json.dumps(record.get("geographic_scope", []), ensure_ascii=False, separators=(",", ":")),
                    json.dumps(dataset_scope, ensure_ascii=False, separators=(",", ":")),
                    record["usage_type"],
                    record["evidence_class"],
                    record["review_status"],
                    taxon_id,
                    taxon_ref.get("accepted_taxon_id"),
                    taxon_ref.get("relation_status", "unlinked"),
                    taxon_ref.get("scientific_name_at_source"),
                    taxon_provider,
                    taxon_release,
                    match.get("method"),
                    match.get("confidence"),
                    provenance["provider"],
                    provenance["dataset"],
                    provenance.get("dataset_release"),
                    provenance["record_id"],
                    provenance.get("source_url"),
                    provenance.get("source_citation"),
                    json.dumps(source_references, ensure_ascii=False, separators=(",", ":")),
                    statement_id,
                    provenance.get("source_statement_rank"),
                    provenance["retrieved_at"],
                    provenance["license"],
                    provenance.get("license_url"),
                    provenance.get("attribution"),
                ))
                assertion_count += 1
                if len(batch) >= batch_size:
                    flush_batch()

        flush_batch()
        connection.executescript(
            """
            CREATE INDEX idx_assertions_name_key ON assertions(name_key COLLATE NOCASE);
            CREATE INDEX idx_assertions_language_name ON assertions(language_tag, name_key COLLATE NOCASE);
            CREATE INDEX idx_assertions_source_name ON assertions(source_provider, name_key COLLATE NOCASE);
            CREATE INDEX idx_assertions_taxon ON assertions(taxon_id);
            CREATE INDEX idx_assertions_accepted_taxon ON assertions(accepted_taxon_id);
            CREATE INDEX idx_assertions_review ON assertions(review_status, evidence_class);
            """
        )
        source_summaries = [
            {
                "provider": key[0],
                "dataset": key[1],
                "dataset_release": key[2] or None,
                "license": key[3],
                "license_url": key[4] or None,
                "attribution": key[5] or None,
                "dataset_scope": list(key[6]),
                "assertion_count": count,
            }
            for key, count in sorted(source_counts.items(), key=lambda item: (item[0][0], item[0][1], item[0][2]))
        ]
        taxon_source_summaries = [
            {
                "provider": provider,
                "dataset_release": release,
                "taxon_reference_count": len(identifiers),
            }
            for (provider, release), identifiers in sorted(taxon_ids_by_source.items())
        ]
        metadata = {
            "index_schema_version": _INDEX_SCHEMA_VERSION,
            "source_file": source.name,
            "source_sha256": source_sha256,
            "assertion_count": assertion_count,
            "language_tag_count": len(language_tags),
            "unknown_language_count": unknown_language_count,
            "unique_taxon_references": len(taxon_references),
            "source_count": len(source_summaries),
            "source_summaries": source_summaries,
            "taxon_source_summaries": taxon_source_summaries,
            "evidence_class_counts": dict(sorted(evidence_counts.items())),
            "review_status_counts": dict(sorted(review_counts.items())),
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        if len(source_summaries) == 1:
            metadata["source_provider"] = source_summaries[0]["provider"]
            metadata["source_dataset"] = source_summaries[0]["dataset"]
            metadata["source_license"] = source_summaries[0]["license"]
        if len(taxon_source_summaries) == 1:
            only_taxon_source = taxon_source_summaries[0]
            metadata["taxonomic_backbone"] = (
                f"{only_taxon_source['provider']} {only_taxon_source['dataset_release']}"
            )
            if only_taxon_source["provider"] == "World Flora Online":
                metadata["unique_wfo_name_usages"] = only_taxon_source["taxon_reference_count"]
        connection.executemany(
            "INSERT INTO metadata(key, value) VALUES (?, ?)",
            [(key, json.dumps(value, ensure_ascii=False, sort_keys=True)) for key, value in metadata.items()],
        )
        connection.commit()
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
        connection.close()
        connection = None

        if destination.exists():
            raise FileExistsError(destination)
        os.rename(temporary, destination)
        temporary = None
        report = {
            "status": "built",
            "output": str(destination),
            "database_bytes": destination.stat().st_size,
            "source_sha256": source_sha256,
            "assertion_count": assertion_count,
            "language_tag_count": len(language_tags),
            "unknown_language_count": unknown_language_count,
            "unique_taxon_references": len(taxon_references),
            "source_summaries": source_summaries,
            "taxon_source_summaries": taxon_source_summaries,
            "evidence_class_counts": dict(sorted(evidence_counts.items())),
            "review_status_counts": dict(sorted(review_counts.items())),
        }
        if len(taxon_source_summaries) == 1 and taxon_source_summaries[0]["provider"] == "World Flora Online":
            report["unique_wfo_name_usages"] = taxon_source_summaries[0]["taxon_reference_count"]
        return report
    finally:
        if connection is not None:
            connection.close()
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class VernacularDatabase:
    """Read-only query interface over a derived vernacular-name search index."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        uri = self.path.resolve().as_uri() + "?mode=ro"
        self._connection = sqlite3.connect(uri, uri=True)
        self._connection.row_factory = sqlite3.Row
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in {1, _INDEX_SCHEMA_VERSION}:
            self._connection.close()
            raise ValueError(f"Unsupported vernacular index schema version: {version}")
        self._schema_version = version

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "VernacularDatabase":
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

    def metadata(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for row in self._connection.execute("SELECT key, value FROM metadata ORDER BY key"):
            result[row["key"]] = json.loads(row["value"])
        return result

    def counts(self) -> dict[str, int]:
        metadata = self.metadata()
        counts = {
            "assertions": int(metadata.get("assertion_count", 0)),
            "language_tags": int(metadata.get("language_tag_count", 0)),
            "unknown_language": int(metadata.get("unknown_language_count", 0)),
            "taxon_references": int(
                metadata.get("unique_taxon_references", metadata.get("unique_wfo_name_usages", 0))
            ),
        }
        if "unique_wfo_name_usages" in metadata:
            counts["wfo_name_usages"] = int(metadata["unique_wfo_name_usages"])
        return counts

    def sources(self) -> list[dict[str, Any]]:
        metadata = self.metadata()
        summaries = metadata.get("source_summaries")
        if isinstance(summaries, list):
            return summaries
        provider = metadata.get("source_provider")
        if not provider:
            return []
        return [{
            "provider": provider,
            "dataset": metadata.get("source_dataset"),
            "dataset_release": None,
            "license": metadata.get("source_license"),
            "assertion_count": int(metadata.get("assertion_count", 0)),
            "dataset_scope": [],
        }]

    def languages(self, limit: int = 500) -> list[dict[str, Any]]:
        if not 1 <= limit <= 1_000:
            raise ValueError("Language limit must be between 1 and 1000.")
        rows = self._connection.execute(
            """
            SELECT language_tag, COUNT(*) AS assertion_count
            FROM assertions
            WHERE language_tag IS NOT NULL
            GROUP BY language_tag
            ORDER BY assertion_count DESC, language_tag
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(row) for row in rows]

    def search_names(
        self,
        query: str,
        *,
        language_tag: str | None = None,
        source_provider: str | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        normalised = _normalise_name(query)
        if (
            len(normalised) < 2
            or len(normalised) > 120
            or "%" in normalised
            or "_" in normalised
            or any(ord(character) < 32 for character in normalised)
        ):
            raise ValueError("Search query must contain 2–120 characters without wildcard characters.")
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")
        if language_tag is not None and not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", language_tag):
            raise ValueError("Language tag filter must be a valid BCP 47 tag.")
        if source_provider is not None and (
            not source_provider.strip()
            or len(source_provider) > 128
            or any(ord(character) < 32 for character in source_provider)
        ):
            raise ValueError("Source provider filter must contain 1–128 printable characters.")

        conditions = ["name_key LIKE ?"]
        parameters: list[Any] = [normalised + "%"]
        if language_tag is not None:
            conditions.append("language_tag = ?")
            parameters.append(language_tag)
        if source_provider is not None:
            conditions.append("source_provider = ?")
            parameters.append(source_provider)
        parameters.append(limit)
        rows = self._connection.execute(
            "SELECT * FROM assertions WHERE " + " AND ".join(conditions) +
            " ORDER BY name_key, language_tag, source_provider, scientific_name_at_source, assertion_id LIMIT ?",
            parameters,
        )
        results = []
        for row in rows:
            item = dict(row)
            item["geographic_scope"] = json.loads(item.pop("geographic_scope_json"))
            item["dataset_scope"] = json.loads(item.pop("dataset_scope_json", "[]"))
            if "is_preferred" in item:
                preferred = item["is_preferred"]
                item["is_preferred"] = None if preferred is None else bool(preferred)
            item["source_references"] = json.loads(item.pop("source_references_json"))
            item["source_reference_count"] = len(item["source_references"])
            results.append(item)
        return results
