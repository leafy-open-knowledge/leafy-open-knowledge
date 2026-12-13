"""Reproducible import of the World Flora Online Plant List into SQLite.

The importer preserves WFO's source-native name, taxon, synonym, reference and
type-material records. It never merges taxonomic concepts from other providers.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
import tempfile
import unicodedata
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ZENODO_RECORD_ID = "20782718"
ZENODO_API_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}"
ZENODO_RECORD_DOI = "10.5281/zenodo.20782718"
WFO_CONCEPT_DOI = "10.5281/zenodo.7460141"
WFO_RELEASE = "2026-06"
WFO_TITLE = "World Flora Online Plant List 2026-06"
ZENODO_RECORD_TITLE = "World Flora Online Plant List June 2026"
WFO_ARCHIVE_NAME = "wfo_plantlist_2026-06.zip"
WFO_ARCHIVE_SIZE = 132_643_291
WFO_ARCHIVE_MD5 = "02f989b01b8eb142ec5934bd634b3876"
WFO_LICENSE_ID = "cc-zero"
WFO_LICENSE_NAME = "CC0 1.0 Universal"
WFO_LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"

TABLES: dict[str, tuple[str, tuple[tuple[str, str], ...]]] = {
    "name.tsv": (
        "names",
        (
            ("ID", "id"),
            ("alternativeID", "alternative_id"),
            ("basionymID", "basionym_id"),
            ("scientificName", "scientific_name"),
            ("authorship", "authorship"),
            ("rank", "rank"),
            ("uninomial", "uninomial"),
            ("genus", "genus"),
            ("infragenericEpithet", "infrageneric_epithet"),
            ("specificEpithet", "specific_epithet"),
            ("infraspecificEpithet", "infraspecific_epithet"),
            ("code", "nomenclatural_code"),
            ("referenceID", "reference_id"),
            ("publishedInYear", "published_in_year"),
            ("link", "link"),
        ),
    ),
    "taxon.tsv": (
        "taxa",
        (
            ("ID", "id"),
            ("alternativeID", "alternative_id"),
            ("nameID", "name_id"),
            ("parentID", "parent_id"),
            ("accordingToID", "according_to_id"),
            ("scrutinizer", "scrutinizer"),
            ("scrutinizerID", "scrutinizer_id"),
            ("scrutinizerDate", "scrutinizer_date"),
            ("referenceID", "reference_id"),
            ("extinct", "extinct"),
            ("link", "link"),
        ),
    ),
    "synonym.tsv": (
        "synonyms",
        (
            ("ID", "id"),
            ("taxonID", "taxon_id"),
            ("nameID", "name_id"),
            ("accordingToID", "according_to_id"),
            ("referenceID", "reference_id"),
            ("link", "link"),
        ),
    ),
    "reference.tsv": (
        "bibliographic_references",
        (
            ("ID", "id"),
            ("citation", "citation"),
            ("link", "link"),
            ("doi", "doi"),
            ("remarks", "remarks"),
        ),
    ),
    "typematerial.tsv": (
        "type_material",
        (
            ("ID", "source_id"),
            ("nameID", "name_id"),
            ("citation", "citation"),
            ("link", "link"),
        ),
    ),
}

CREATE_SQL = """
CREATE TABLE dataset_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE names (
    id TEXT PRIMARY KEY,
    alternative_id TEXT NOT NULL,
    basionym_id TEXT NOT NULL,
    scientific_name TEXT NOT NULL,
    scientific_name_key TEXT NOT NULL,
    authorship TEXT NOT NULL,
    rank TEXT NOT NULL,
    uninomial TEXT NOT NULL,
    genus TEXT NOT NULL,
    infrageneric_epithet TEXT NOT NULL,
    specific_epithet TEXT NOT NULL,
    infraspecific_epithet TEXT NOT NULL,
    nomenclatural_code TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    published_in_year TEXT NOT NULL,
    link TEXT NOT NULL
);
CREATE TABLE taxa (
    id TEXT PRIMARY KEY,
    alternative_id TEXT NOT NULL,
    name_id TEXT NOT NULL,
    parent_id TEXT NOT NULL,
    according_to_id TEXT NOT NULL,
    scrutinizer TEXT NOT NULL,
    scrutinizer_id TEXT NOT NULL,
    scrutinizer_date TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    extinct TEXT NOT NULL,
    link TEXT NOT NULL
);
CREATE TABLE synonyms (
    id TEXT PRIMARY KEY,
    taxon_id TEXT NOT NULL,
    name_id TEXT NOT NULL,
    according_to_id TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    link TEXT NOT NULL
);
CREATE TABLE bibliographic_references (
    id TEXT PRIMARY KEY,
    citation TEXT NOT NULL,
    link TEXT NOT NULL,
    doi TEXT NOT NULL,
    remarks TEXT NOT NULL
);
CREATE TABLE type_material (
    row_id INTEGER PRIMARY KEY,
    source_id TEXT NOT NULL,
    name_id TEXT NOT NULL,
    citation TEXT NOT NULL,
    link TEXT NOT NULL
);
CREATE VIEW accepted_taxa AS
SELECT t.id AS taxon_id, t.parent_id, t.alternative_id, t.according_to_id,
       t.scrutinizer, t.scrutinizer_id, t.scrutinizer_date, t.reference_id,
       t.extinct, t.link AS taxon_link, n.id AS name_id, n.scientific_name,
       n.authorship, n.rank, n.nomenclatural_code, n.reference_id AS name_reference_id,
       n.link AS name_link
FROM taxa AS t JOIN names AS n ON n.id = t.name_id;
CREATE VIEW synonym_usages AS
SELECT s.id AS synonym_usage_id, s.taxon_id, s.name_id,
       n.scientific_name, n.authorship, n.rank, n.link AS name_link,
       s.according_to_id, s.reference_id, s.link AS synonym_link
FROM synonyms AS s JOIN names AS n ON n.id = s.name_id;
CREATE VIEW unlinked_names AS
SELECT n.*
FROM names AS n
WHERE NOT EXISTS (SELECT 1 FROM taxa AS t WHERE t.name_id = n.id)
  AND NOT EXISTS (SELECT 1 FROM synonyms AS s WHERE s.name_id = n.id);
CREATE VIEW name_relations AS
SELECT n.id AS name_id, n.scientific_name, n.authorship, n.rank,
       CASE
         WHEN EXISTS (SELECT 1 FROM taxa t WHERE t.name_id = n.id)
          AND EXISTS (SELECT 1 FROM synonyms s WHERE s.name_id = n.id)
           THEN 'conflicting_relations'
         WHEN EXISTS (SELECT 1 FROM taxa t WHERE t.name_id = n.id)
           THEN 'accepted'
         WHEN EXISTS (SELECT 1 FROM synonyms s WHERE s.name_id = n.id)
           THEN 'synonym'
         ELSE 'unlinked'
       END AS relation_status
FROM names AS n;
"""


def normalize_scientific_name(value: str) -> str:
    """Normalize whitespace and case without removing nomenclatural punctuation."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _hash_file(path: Path) -> tuple[str, str, int]:
    md5 = hashlib.md5()
    sha256 = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            size += len(chunk)
            md5.update(chunk)
            sha256.update(chunk)
    return md5.hexdigest(), sha256.hexdigest(), size


def _request_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Leafy-Open-Knowledge/0.3"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"Source returned HTTP {response.status}: {url}")
        payload = json.load(response)
    if not isinstance(payload, dict):
        raise RuntimeError("Source metadata response is not a JSON object")
    return payload


def download_wfo_archive(cache_dir: str | Path) -> Path:
    """Download the pinned WFO ColDP archive after checking source and CC0 metadata."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    metadata = _request_json(ZENODO_API_URL)
    record = metadata.get("metadata", {})
    if record.get("title") != ZENODO_RECORD_TITLE or record.get("version") != WFO_RELEASE:
        raise RuntimeError("Zenodo record title or version changed; refusing an unreviewed source update")
    if record.get("doi") != ZENODO_RECORD_DOI:
        raise RuntimeError("Zenodo record DOI changed; refusing an unreviewed source update")
    if record.get("license", {}).get("id") != WFO_LICENSE_ID:
        raise RuntimeError("WFO archive is not explicitly CC0 in Zenodo metadata")

    matches = [item for item in metadata.get("files", []) if item.get("key") == WFO_ARCHIVE_NAME]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {WFO_ARCHIVE_NAME} file in Zenodo record")
    source_file = matches[0]
    if source_file.get("size") != WFO_ARCHIVE_SIZE:
        raise RuntimeError("WFO archive size changed; review the new release before importing")
    if source_file.get("checksum") != f"md5:{WFO_ARCHIVE_MD5}":
        raise RuntimeError("WFO archive checksum metadata changed; review the new release")

    archive = cache / WFO_ARCHIVE_NAME
    manifest_path = cache / f"{WFO_ARCHIVE_NAME}.manifest.json"
    if archive.exists():
        md5, sha256, size = _hash_file(archive)
        if md5 == WFO_ARCHIVE_MD5 and size == WFO_ARCHIVE_SIZE:
            if not manifest_path.exists():
                manifest = {
                    "source_record_doi": ZENODO_RECORD_DOI,
                    "release": WFO_RELEASE,
                    "archive": WFO_ARCHIVE_NAME,
                    "md5": md5,
                    "sha256": sha256,
                    "size": size,
                    "retrieved_at": _utc_now(),
                }
                manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            return archive
        raise RuntimeError("Existing cached WFO archive failed checksum; it was preserved")

    url = source_file.get("links", {}).get("self")
    if not url:
        raise RuntimeError("Zenodo did not provide a file download URL")
    temp = cache / f"{WFO_ARCHIVE_NAME}.part"
    md5_hash = hashlib.md5()
    sha_hash = hashlib.sha256()
    size = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Leafy-Open-Knowledge/0.3"})
        with urllib.request.urlopen(request, timeout=120) as response, temp.open("wb") as target:
            while True:
                chunk = response.read(8 * 1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                md5_hash.update(chunk)
                sha_hash.update(chunk)
                size += len(chunk)
            target.flush()
            os.fsync(target.fileno())
        if size != WFO_ARCHIVE_SIZE or md5_hash.hexdigest() != WFO_ARCHIVE_MD5:
            raise RuntimeError("Downloaded WFO archive failed size or MD5 verification")
        os.replace(temp, archive)
        manifest = {
            "source_record_doi": ZENODO_RECORD_DOI,
            "release": WFO_RELEASE,
            "archive": WFO_ARCHIVE_NAME,
            "md5": md5_hash.hexdigest(),
            "sha256": sha_hash.hexdigest(),
            "size": size,
            "retrieved_at": _utc_now(),
        }
        manifest_temp = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
        manifest_temp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.replace(manifest_temp, manifest_path)
    except Exception:
        if temp.exists():
            temp.unlink()
        raise
    return archive


def _create_table_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(CREATE_SQL)


def _insert_source_table(
    connection: sqlite3.Connection,
    archive: zipfile.ZipFile,
    member: str,
    table: str,
    fields: tuple[tuple[str, str], ...],
    batch_size: int = 10_000,
) -> int:
    target_columns = [target for _, target in fields]
    if table == "names":
        target_columns.insert(4, "scientific_name_key")
    if table == "type_material":
        target_columns = ["source_id", "name_id", "citation", "link"]
    placeholders = ",".join("?" for _ in target_columns)
    sql = f"INSERT INTO {table} ({','.join(target_columns)}) VALUES ({placeholders})"
    inserted = 0
    batch: list[tuple[str, ...]] = []
    with archive.open(member) as binary:
        with io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as text:
            reader = csv.DictReader(text, delimiter="\t")
            expected_headers = [source for source, _ in fields]
            if reader.fieldnames != expected_headers:
                raise RuntimeError(
                    f"Unexpected columns in {member}: {reader.fieldnames!r}; expected {expected_headers!r}"
                )
            for row in reader:
                if None in row:
                    raise RuntimeError(f"Malformed extra columns in {member} near line {reader.line_num}")
                values = [(row.get(source) or "") for source, _ in fields]
                if not values[0]:
                    raise RuntimeError(f"Empty source identifier in {member} near line {reader.line_num}")
                if table == "names":
                    scientific_name = row.get("scientificName") or ""
                    if not scientific_name:
                        raise RuntimeError(f"Empty scientific name in {member} near line {reader.line_num}")
                    values.insert(4, normalize_scientific_name(scientific_name))
                batch.append(tuple(values))
                if len(batch) >= batch_size:
                    connection.executemany(sql, batch)
                    inserted += len(batch)
                    batch.clear()
            if batch:
                connection.executemany(sql, batch)
                inserted += len(batch)
    return inserted


def _integrity_report(connection: sqlite3.Connection) -> dict[str, Any]:
    queries = {
        "names_without_relation": """
            SELECT COUNT(*) FROM unlinked_names
        """,
        "accepted_synonym_name_conflicts": """
            SELECT COUNT(*) FROM taxa t JOIN synonyms s ON s.name_id = t.name_id
        """,
        "taxa_missing_name": """
            SELECT COUNT(*) FROM taxa t LEFT JOIN names n ON n.id = t.name_id WHERE n.id IS NULL
        """,
        "taxa_missing_parent": """
            SELECT COUNT(*) FROM taxa t LEFT JOIN taxa p ON p.id = t.parent_id
            WHERE t.parent_id <> '' AND p.id IS NULL
        """,
        "synonyms_missing_name": """
            SELECT COUNT(*) FROM synonyms s LEFT JOIN names n ON n.id = s.name_id WHERE n.id IS NULL
        """,
        "synonyms_missing_accepted_taxon": """
            SELECT COUNT(*) FROM synonyms s LEFT JOIN taxa t ON t.id = s.taxon_id WHERE t.id IS NULL
        """,
        "type_material_missing_name": """
            SELECT COUNT(*) FROM type_material tm LEFT JOIN names n ON n.id = tm.name_id WHERE n.id IS NULL
        """,
    }
    result = {key: connection.execute(query).fetchone()[0] for key, query in queries.items()}
    return result


def _build_report(connection: sqlite3.Connection, archive_info: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    counts = {
        table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("names", "taxa", "synonyms", "bibliographic_references", "type_material")
    }
    all_name_ranks = {
        row[0] or "(blank)": row[1]
        for row in connection.execute(
            "SELECT rank, COUNT(*) FROM names GROUP BY rank ORDER BY COUNT(*) DESC"
        )
    }
    accepted_ranks = {
        row[0] or "(blank)": row[1]
        for row in connection.execute(
            """SELECT n.rank, COUNT(*) FROM taxa t JOIN names n ON n.id=t.name_id
               GROUP BY n.rank ORDER BY COUNT(*) DESC"""
        )
    }
    synonym_ranks = {
        row[0] or "(blank)": row[1]
        for row in connection.execute(
            """SELECT n.rank, COUNT(*) FROM synonyms s JOIN names n ON n.id=s.name_id
               GROUP BY n.rank ORDER BY COUNT(*) DESC"""
        )
    }
    integrity = _integrity_report(connection)
    warnings = [f"{key}={value}" for key, value in integrity.items() if value]
    return {
        "report_schema_version": "1.0.0",
        "generated_at": _utc_now(),
        "source": source,
        "archive": archive_info,
        "record_counts": counts,
        "name_rank_counts": all_name_ranks,
        "accepted_taxon_rank_counts": accepted_ranks,
        "synonym_rank_counts": synonym_ranks,
        "integrity": integrity,
        "warnings": warnings,
        "interpretation": {
            "names": "Source name records; not a count of accepted species.",
            "taxa": "Source taxonomic concept records in the pinned WFO release.",
            "synonyms": "Source synonym-to-taxon relationships; not additional accepted taxa.",
            "unlinked_names": "Names without an accepted taxon or synonym relation in this export; no status is inferred.",
            "cross_source_conflicts": "No other taxonomic source is merged into this database.",
        },
    }


def build_wfo_database(
    archive_path: str | Path,
    output_path: str | Path,
    *,
    overwrite: bool = False,
    verify_archive_checksum: bool = True,
) -> dict[str, Any]:
    """Build a source-faithful, indexed SQLite database from a WFO ColDP archive."""
    archive_file = Path(archive_path)
    output = Path(output_path)
    if not archive_file.is_file() or not zipfile.is_zipfile(archive_file):
        raise ValueError(f"Not a readable ZIP archive: {archive_file}")
    if output.exists() and not overwrite:
        raise FileExistsError(f"Output already exists; choose a new path or explicit overwrite: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)

    md5, sha256, archive_size = _hash_file(archive_file)
    if verify_archive_checksum and (md5 != WFO_ARCHIVE_MD5 or archive_size != WFO_ARCHIVE_SIZE):
        raise RuntimeError("Archive checksum or size does not match the pinned official WFO 2026-06 file")
    manifest_path = archive_file.with_name(f"{archive_file.name}.manifest.json")
    download_manifest: dict[str, Any] = {}
    if manifest_path.exists():
        download_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    archive_info = {
        "filename": archive_file.name,
        "size_bytes": archive_size,
        "md5": md5,
        "sha256": sha256,
        "retrieved_at": download_manifest.get("retrieved_at"),
    }

    fd, temp_name = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".building", dir=output.parent)
    os.close(fd)
    temp_output = Path(temp_name)
    temp_output.unlink()
    connection: sqlite3.Connection | None = None
    try:
        with zipfile.ZipFile(archive_file) as archive:
            if "metadata.json" not in archive.namelist():
                raise RuntimeError("WFO ColDP archive has no metadata.json")
            source = json.loads(archive.read("metadata.json").decode("utf-8"))
            if source.get("title") != WFO_TITLE or not str(source.get("version", "")).startswith(WFO_RELEASE):
                raise RuntimeError("WFO package title or release does not match the pinned 2026-06 source")
            if source.get("issued") != "2026-06-21":
                raise RuntimeError("WFO package issue date changed; review the source release")
            required_members = set(TABLES) | {"metadata.json"}
            missing = required_members - set(archive.namelist())
            if missing:
                raise RuntimeError(f"WFO ColDP archive is missing required members: {sorted(missing)}")

            connection = sqlite3.connect(temp_output)
            connection.execute("PRAGMA journal_mode=DELETE")
            connection.execute("PRAGMA synchronous=FULL")
            connection.execute("PRAGMA temp_store=FILE")
            connection.execute("PRAGMA cache_size=-65536")
            connection.execute("PRAGMA user_version=1")
            _create_table_schema(connection)

            source_manifest = {
                "provider": "World Flora Online Consortium",
                "release": WFO_RELEASE,
                "source_title": source.get("title"),
                "source_version": source.get("version"),
                "issued": source.get("issued"),
                "source_concept_doi": source.get("doi"),
                "zenodo_record_doi": ZENODO_RECORD_DOI,
                "zenodo_record_id": ZENODO_RECORD_ID,
                "license": WFO_LICENSE_NAME,
                "license_url": WFO_LICENSE_URL,
                "source_url": f"https://zenodo.org/records/{ZENODO_RECORD_ID}",
                "api_url": ZENODO_API_URL,
                "archive": archive_info,
                "creator": source.get("creator", []),
                "editor_count": len(source.get("editor", [])),
                "description": source.get("description", ""),
                "downloaded_at": archive_info["retrieved_at"],
                "built_at": _utc_now(),
            }
            connection.executemany(
                "INSERT INTO dataset_metadata(key, value) VALUES (?, ?)",
                [(key, json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value or ""))
                 for key, value in source_manifest.items()],
            )

            inserted: dict[str, int] = {}
            for member, (table, fields) in TABLES.items():
                inserted[table] = _insert_source_table(connection, archive, member, table, fields)

            connection.executescript("""
                CREATE INDEX idx_names_scientific_name_key ON names(scientific_name_key);
                CREATE INDEX idx_names_rank ON names(rank);
                CREATE INDEX idx_taxa_name_id ON taxa(name_id);
                CREATE INDEX idx_taxa_parent_id ON taxa(parent_id);
                CREATE INDEX idx_synonyms_name_id ON synonyms(name_id);
                CREATE INDEX idx_synonyms_taxon_id ON synonyms(taxon_id);
                CREATE INDEX idx_references_doi ON bibliographic_references(doi);
                CREATE INDEX idx_type_material_name_id ON type_material(name_id);
            """)
            connection.commit()

            integrity = _integrity_report(connection)
            critical = (
                "taxa_missing_name",
                "synonyms_missing_name",
                "synonyms_missing_accepted_taxon",
            )
            failures = {key: integrity[key] for key in critical if integrity[key]}
            if failures:
                raise RuntimeError(f"WFO relationship integrity checks failed: {failures}")
            check = connection.execute("PRAGMA integrity_check").fetchone()[0]
            if check != "ok":
                raise RuntimeError(f"SQLite integrity_check failed: {check}")

            report = _build_report(connection, archive_info, source_manifest)
            report["inserted_rows"] = inserted
            connection.commit()
        connection.close()
        connection = None

        report_path = output.with_suffix(output.suffix + ".report.json")
        report_temp = report_path.with_suffix(report_path.suffix + ".tmp")
        report_temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temp_output, output)
        os.replace(report_temp, report_path)
        return report
    except Exception:
        if connection is not None:
            connection.close()
        if temp_output.exists():
            temp_output.unlink()
        raise
