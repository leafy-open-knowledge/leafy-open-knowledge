"""Import source-preserving vernacular assertions from a pinned VASCAN Darwin Core Archive."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from jsonschema import Draft202012Validator, FormatChecker

from leafy_open_knowledge.validator import load_vernacular_name_schema


_DWC_NS = "{http://rs.tdwg.org/dwc/text/}"
_URL_PATTERN = re.compile(r"https?://[^\s<>()]+", re.IGNORECASE)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _local_text(root: ET.Element, local_name: str) -> list[str]:
    return [
        " ".join("".join(node.itertext()).split())
        for node in root.iter()
        if node.tag.split("}")[-1] == local_name and " ".join("".join(node.itertext()).split())
    ]


def _validate_archive_layout(archive: zipfile.ZipFile) -> None:
    names = set(archive.namelist())
    required_files = {"meta.xml", "eml.xml", "taxon.txt", "vernacularname.txt"}
    missing = required_files - names
    if missing:
        raise ValueError(f"VASCAN archive is missing required files: {', '.join(sorted(missing))}")

    meta = ET.fromstring(archive.read("meta.xml"))
    core = meta.find(f"{_DWC_NS}core")
    if core is None or core.attrib.get("rowType") != "http://rs.tdwg.org/dwc/terms/Taxon":
        raise ValueError("VASCAN archive does not declare a Darwin Core Taxon core.")

    extensions = [
        node for node in meta.findall(f"{_DWC_NS}extension")
        if node.attrib.get("rowType") == "http://rs.gbif.org/terms/1.0/VernacularName"
    ]
    if len(extensions) != 1:
        raise ValueError("VASCAN archive must declare exactly one VernacularName extension.")

    core_terms = {field.attrib.get("term", "").rsplit("/", 1)[-1] for field in core.findall(f"{_DWC_NS}field")}
    vernacular_terms = {
        field.attrib.get("term", "").rsplit("/", 1)[-1]
        for field in extensions[0].findall(f"{_DWC_NS}field")
    }
    required_core_terms = {"taxonID", "acceptedNameUsageID", "scientificName", "taxonomicStatus", "references", "bibliographicCitation"}
    required_vernacular_terms = {"vernacularName", "source", "language", "isPreferredName"}
    if not required_core_terms.issubset(core_terms):
        raise ValueError("VASCAN Taxon core is missing required Darwin Core fields.")
    if not required_vernacular_terms.issubset(vernacular_terms):
        raise ValueError("VASCAN VernacularName extension is missing required fields.")


def _read_tsv(archive: zipfile.ZipFile, member: str) -> list[dict[str, str]]:
    with archive.open(member, "r") as binary:
        text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(text, delimiter="\t")
        if not reader.fieldnames:
            raise ValueError(f"{member} has no header row.")
        return list(reader)


def _https_source_url(raw_url: str, template: str, taxon_id: str) -> str:
    if raw_url:
        parsed = urlsplit(raw_url)
        if parsed.scheme in {"http", "https"} and parsed.hostname == "data.canadensys.net":
            return urlunsplit(("https", parsed.netloc, parsed.path, parsed.query, parsed.fragment))
        if parsed.scheme == "https":
            return raw_url
    return template.format(taxon_id=taxon_id)


def _reference(source: str) -> list[dict[str, str]]:
    if not source:
        return []
    item: dict[str, str] = {"stated_in": source}
    match = _URL_PATTERN.search(source)
    if match:
        item["reference_url"] = match.group(0).rstrip(".,;]")
    return [item]


def import_vascan_vernacular(
    archive_path: str | Path,
    manifest_path: str | Path,
    output_path: str | Path,
    *,
    retrieved_at: str | None = None,
) -> dict[str, Any]:
    """Convert a checksum-pinned VASCAN archive into validated, source-scoped JSONL.

    Exact duplicate extension rows are skipped and counted. Conflicting rows,
    unexpected source metadata, missing core links and schema errors abort the
    build. The output is published atomically and is never overwritten.
    """
    archive_file = Path(archive_path).expanduser().resolve()
    manifest_file = Path(manifest_path).expanduser().resolve()
    destination = Path(output_path).expanduser().resolve()
    if not archive_file.is_file():
        raise FileNotFoundError(archive_file)
    if not manifest_file.is_file():
        raise FileNotFoundError(manifest_file)
    if destination.exists():
        raise FileExistsError(destination)
    if destination in {archive_file, manifest_file}:
        raise ValueError("The JSONL output must not overwrite the source archive or manifest.")

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("provider") != "VASCAN":
        raise ValueError("Unsupported or non-VASCAN source manifest.")
    expected_hash = manifest.get("archive_sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError("The VASCAN manifest must pin a lowercase SHA-256 archive checksum.")
    actual_hash = _sha256(archive_file)
    if actual_hash != expected_hash:
        raise ValueError(f"VASCAN archive checksum mismatch: expected {expected_hash}, received {actual_hash}.")

    license_value = manifest.get("license")
    license_url = manifest.get("license_url")
    if license_value != "CC0 1.0 Universal" or license_url != "https://creativecommons.org/publicdomain/zero/1.0/":
        raise ValueError("This importer currently accepts only the pinned VASCAN CC0 1.0 source release.")

    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("retrieved_at must be an ISO 8601 timestamp.") from error

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    validator = Draft202012Validator(load_vernacular_name_schema(), format_checker=FormatChecker())
    expected_counts = manifest.get("expected_counts", {})

    try:
        with zipfile.ZipFile(archive_file) as archive:
            _validate_archive_layout(archive)
            eml = ET.fromstring(archive.read("eml.xml"))
            titles = _local_text(eml, "title")
            rights = _local_text(eml, "intellectualRights")
            pub_dates = _local_text(eml, "pubDate")
            expected_title = manifest["title"]
            if expected_title not in titles:
                raise ValueError("Embedded VASCAN EML title does not match the pinned source manifest.")
            if not any("CC0 1.0" in text for text in rights):
                raise ValueError("Embedded VASCAN EML does not explicitly declare CC0 1.0 rights.")
            if manifest.get("published_at") not in pub_dates:
                raise ValueError("Embedded VASCAN EML publication date does not match the source manifest.")

            taxa_rows = _read_tsv(archive, "taxon.txt")
            vernacular_rows = _read_tsv(archive, "vernacularname.txt")
            if expected_counts.get("taxon_records") is not None and len(taxa_rows) != expected_counts["taxon_records"]:
                raise ValueError("VASCAN taxon row count differs from the pinned source manifest.")
            if expected_counts.get("vernacular_rows") is not None and len(vernacular_rows) != expected_counts["vernacular_rows"]:
                raise ValueError("VASCAN vernacular row count differs from the pinned source manifest.")

            taxa_by_core_id: dict[str, dict[str, str]] = {}
            taxon_ids: set[str] = set()
            for row in taxa_rows:
                core_id = row.get("id", "")
                taxon_id = row.get("taxonID", "")
                if not core_id or not taxon_id:
                    raise ValueError("VASCAN contains a taxon row without a core ID or taxonID.")
                if core_id in taxa_by_core_id or taxon_id in taxon_ids:
                    raise ValueError(f"VASCAN contains a duplicate taxon identifier: {taxon_id!r}.")
                taxa_by_core_id[core_id] = row
                taxon_ids.add(taxon_id)

            seen_signatures: set[str] = set()
            seen_assertions: set[str] = set()
            duplicate_rows = 0
            taxon_ids_with_names: set[str] = set()
            assertion_count = 0
            language_tags: set[str] = set()
            source_template = manifest["source_url_template"]
            dataset_key = manifest["dataset_key"]
            dataset_release = manifest["dataset_version"]
            scope = manifest.get("dataset_scope", [])
            attribution = manifest["attribution"]

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                prefix=destination.name + ".",
                suffix=".tmp",
                dir=destination.parent,
                delete=False,
            ) as output:
                temporary = Path(output.name)
                for line_number, row in enumerate(vernacular_rows, start=2):
                    core_id = row.get("id", "")
                    taxon = taxa_by_core_id.get(core_id)
                    if taxon is None:
                        raise ValueError(f"vernacularname.txt:{line_number}: missing Taxon core row for id {core_id!r}.")

                    name = row.get("vernacularName", "")
                    language_code = row.get("language", "").strip()
                    if not name:
                        raise ValueError(f"vernacularname.txt:{line_number}: empty vernacularName.")
                    if language_code and re.fullmatch(r"[A-Za-z]{2}", language_code):
                        language_tag = language_code.lower()
                        language = {"tag_status": "known", "bcp47": language_tag}
                        language_tags.add(language_tag)
                    else:
                        language_tag = None
                        language = {"tag_status": "unknown"}

                    preferred_raw = row.get("isPreferredName", "").strip().lower()
                    if preferred_raw not in {"true", "false"}:
                        raise ValueError(f"vernacularname.txt:{line_number}: invalid isPreferredName {preferred_raw!r}.")
                    preferred = preferred_raw == "true"

                    taxon_id = taxon["taxonID"]
                    source_text = row.get("source", "").strip()
                    signature_payload = [
                        dataset_key, taxon_id, name, language_tag, source_text, preferred
                    ]
                    signature = json.dumps(signature_payload, ensure_ascii=False, separators=(",", ":"))
                    signature_hash = hashlib.sha256(signature.encode("utf-8")).hexdigest()
                    if signature_hash in seen_signatures:
                        duplicate_rows += 1
                        continue
                    seen_signatures.add(signature_hash)

                    status = (taxon.get("taxonomicStatus") or "").strip().lower()
                    accepted_id = (taxon.get("acceptedNameUsageID") or "").strip()
                    if status == "accepted":
                        relation_status = "accepted"
                    elif status == "synonym" and accepted_id:
                        relation_status = "synonym"
                    else:
                        relation_status = "unlinked"
                    taxon_ref: dict[str, Any] = {
                        "provider": "VASCAN",
                        "taxon_id": taxon_id,
                        "dataset_release": dataset_release,
                        "scientific_name_at_source": taxon.get("scientificName", ""),
                        "relation_status": relation_status,
                    }
                    if relation_status == "synonym":
                        taxon_ref["accepted_taxon_id"] = accepted_id

                    source_url = _https_source_url(
                        taxon.get("references", ""),
                        source_template,
                        taxon_id,
                    )
                    citation = source_text or taxon.get("bibliographicCitation", "") or manifest["citation"]
                    record_id = f"vascan:{dataset_key}:vernacular:{taxon_id}:{signature_hash[:24]}"
                    assertion_id = f"vascan:{dataset_key}:{signature_hash}"
                    if assertion_id in seen_assertions:
                        raise ValueError(f"VASCAN produced a conflicting duplicate assertion at line {line_number}.")
                    seen_assertions.add(assertion_id)

                    record = {
                        "assertion_id": assertion_id,
                        "taxon_ref": taxon_ref,
                        "name": {"verbatim": name, "is_preferred": preferred},
                        "language": language,
                        "usage_type": "common",
                        "evidence_class": "source_attested",
                        "review_status": "pending",
                        "taxon_match": {
                            "method": "source_native",
                            "confidence": 1.0,
                            "notes": "The Darwin Core VernacularName extension links to this VASCAN taxon row through its core ID; this is not a crosswalk to WFO.",
                        },
                        "provenance": {
                            "provider": "VASCAN / Canadensys",
                            "dataset": manifest["title"],
                            "dataset_release": dataset_release,
                            "dataset_scope": scope,
                            "record_id": record_id,
                            "source_url": source_url,
                            "retrieved_at": timestamp,
                            "license": license_value,
                            "license_url": license_url,
                            "attribution": attribution,
                            "source_citation": citation,
                            "source_references": _reference(source_text),
                        },
                    }
                    errors = sorted(
                        validator.iter_errors(record),
                        key=lambda error: list(map(str, error.absolute_path)),
                    )
                    if errors:
                        first = errors[0]
                        location = "/".join(map(str, first.absolute_path)) or "<root>"
                        raise ValueError(
                            f"VASCAN assertion at line {line_number}: {location}: {first.message}"
                        )
                    output.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
                    assertion_count += 1
                    taxon_ids_with_names.add(taxon_id)

                output.flush()
                os.fsync(output.fileno())

        if expected_counts.get("exact_duplicate_vernacular_rows") is not None:
            if duplicate_rows != expected_counts["exact_duplicate_vernacular_rows"]:
                raise ValueError(
                    "VASCAN exact duplicate-row count differs from the pinned manifest: "
                    f"expected {expected_counts['exact_duplicate_vernacular_rows']}, received {duplicate_rows}."
                )
        if expected_counts.get("unique_assertions") is not None and assertion_count != expected_counts["unique_assertions"]:
            raise ValueError("VASCAN unique assertion count differs from the pinned source manifest.")
        if expected_counts.get("taxa_with_vernacular") is not None and len(taxon_ids_with_names) != expected_counts["taxa_with_vernacular"]:
            raise ValueError("VASCAN taxon-with-vernacular count differs from the pinned source manifest.")

        if destination.exists():
            raise FileExistsError(destination)
        os.rename(temporary, destination)
        temporary = None
        return {
            "status": "built",
            "output": str(destination),
            "output_bytes": destination.stat().st_size,
            "archive_sha256": actual_hash,
            "taxon_records": len(taxa_rows),
            "vernacular_rows": len(vernacular_rows),
            "assertion_count": assertion_count,
            "duplicate_rows_skipped": duplicate_rows,
            "taxa_with_vernacular": len(taxon_ids_with_names),
            "language_tags": sorted(language_tags),
            "evidence_class": "source_attested",
            "review_status": "pending",
            "dataset_scope": scope,
        }
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
