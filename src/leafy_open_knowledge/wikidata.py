"""Import sourced Wikidata taxon common-name statements linked by WFO IDs.

Wikidata is treated as a community-maintained assertion source, not a botanical
authority. Imported names remain pending review and retain statement references.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from leafy_open_knowledge import __version__

WDQS_ENDPOINTS = {
    "v2": "https://query-next.wikidata.org/sparql",
    "v1": "https://query.wikidata.org/sparql",
}
WDQS_ENDPOINT_ENV = "LEAFY_WDQS_ENDPOINT"
WDQS_MIN_REQUEST_INTERVAL_SECONDS = 0.5
WDQS_USER_AGENT = (
    f"Leafy-Open-Knowledge/{__version__} "
    "(https://github.com/leafy-open-knowledge/leafy-open-knowledge)"
)


def _wdqs_endpoint() -> str:
    """Return an official WDQS endpoint; v2 is the default, v1 is transitional."""
    version = os.environ.get(WDQS_ENDPOINT_ENV, "v2").strip().lower()
    try:
        return WDQS_ENDPOINTS[version]
    except KeyError as error:
        raise ValueError(
            f"{WDQS_ENDPOINT_ENV} must be one of: {', '.join(sorted(WDQS_ENDPOINTS))}"
        ) from error


WIKIDATA_LICENSE = "CC0 1.0 Universal"
WIKIDATA_LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
WFO_ID_PATTERN = re.compile(r"^wfo-\d{10}$")
QID_PATTERN = re.compile(r"/entity/(Q\d+)$")
STATEMENT_PATTERN = re.compile(
    r"^http://www\.wikidata\.org/entity/statement/"
    r"(Q\d+-(?:[0-9A-Fa-f]{16}|[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}))$"
)


def _chunks(values: list[str], size: int) -> Iterable[list[str]]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def _assertion_id(statement_id: str, wfo_id: str) -> str:
    """Identify one source statement-to-WFO-name-usage mapping."""
    mapping_identity = f"{statement_id}|{wfo_id}"
    stable_id = hashlib.sha256(mapping_identity.encode("utf-8")).hexdigest()[:24]
    return f"wikidata-p1843:{stable_id}"


def _utc_now() -> str:
    """Return a second-resolution UTC timestamp for one completed retrieval batch."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Atomically replace a small JSON state/report file in the same directory."""
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=path.name + ".", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def build_sparql_query(wfo_ids: Iterable[str]) -> str:
    """Build a bounded query for non-deprecated P1843 statements on exact WFO IDs."""
    identifiers = sorted(set(wfo_ids))
    if not identifiers:
        raise ValueError("At least one WFO identifier is required")
    invalid = [value for value in identifiers if not WFO_ID_PATTERN.fullmatch(value)]
    if invalid:
        raise ValueError(f"Invalid WFO identifiers: {invalid[:3]!r}")
    values = " ".join(json.dumps(value) for value in identifiers)
    return f"""PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX p: <http://www.wikidata.org/prop/>
PREFIX ps: <http://www.wikidata.org/prop/statement/>
PREFIX wikibase: <http://wikiba.se/ontology#>
SELECT DISTINCT ?item ?wfo ?statement ?name ?rank
WHERE {{
  VALUES ?wfo {{ {values} }}
  ?item wdt:P7715 ?wfo ;
        p:P1843 ?statement .
  ?statement ps:P1843 ?name ;
             wikibase:rank ?rank .
  FILTER(?rank != wikibase:DeprecatedRank)
}}
"""


def build_sparql_reference_query(statement_uris: Iterable[str]) -> str:
    """Build a second-stage query for references on already matched statements."""
    identifiers = sorted(set(statement_uris))
    if not identifiers:
        raise ValueError("At least one Wikidata statement URI is required")
    invalid = [value for value in identifiers if not STATEMENT_PATTERN.fullmatch(value)]
    if invalid:
        raise ValueError(f"Invalid Wikidata statement URIs: {invalid[:3]!r}")
    values = " ".join(f"<{value}>" for value in identifiers)
    return f"""PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX pr: <http://www.wikidata.org/prop/reference/>
SELECT DISTINCT ?statement ?referenceNode ?statedIn ?referenceUrl ?retrievedAt
WHERE {{
  VALUES ?statement {{ {values} }}
  ?statement prov:wasDerivedFrom ?referenceNode .
  OPTIONAL {{ ?referenceNode pr:P248 ?statedIn . }}
  OPTIONAL {{ ?referenceNode pr:P854 ?referenceUrl . }}
  OPTIONAL {{ ?referenceNode pr:P813 ?retrievedAt . }}
}}
"""


def _binding_value(row: dict[str, Any], key: str) -> str | None:
    binding = row.get(key)
    return str(binding.get("value")) if isinstance(binding, dict) and binding.get("value") else None


def _reference_from_row(row: dict[str, Any]) -> dict[str, str] | None:
    reference_node = _binding_value(row, "referenceNode")
    stated_in = _binding_value(row, "statedIn")
    reference_url = _binding_value(row, "referenceUrl")
    retrieved_at = _binding_value(row, "retrievedAt")
    if not any((reference_node, stated_in, reference_url, retrieved_at)):
        return None
    result: dict[str, str] = {}
    if reference_node:
        result["reference_node_id"] = reference_node.rsplit("/", 1)[-1]
    if stated_in:
        result["stated_in"] = stated_in.rsplit("/", 1)[-1]
    if reference_url:
        result["reference_url"] = reference_url
    if retrieved_at:
        result["retrieved_at"] = retrieved_at
    return result


def parse_sparql_results(
    payload: dict[str, Any],
    taxa_by_wfo_id: dict[str, dict[str, str | None]],
    retrieved_at: str,
    wfo_release: str,
) -> list[dict[str, Any]]:
    """Convert SPARQL rows into pending, source-attributed vernacular assertions."""
    bindings = payload.get("results", {}).get("bindings", [])
    grouped: dict[tuple[str, str], dict[str, Any]] = {}

    for row in bindings:
        wfo_id = _binding_value(row, "wfo")
        item_uri = _binding_value(row, "item")
        statement_uri = _binding_value(row, "statement")
        name_binding = row.get("name", {})
        name = name_binding.get("value") if isinstance(name_binding, dict) else None
        language_tag = name_binding.get("xml:lang") if isinstance(name_binding, dict) else None
        rank_uri = _binding_value(row, "rank")
        if not wfo_id or wfo_id not in taxa_by_wfo_id:
            raise ValueError(f"SPARQL returned an unknown WFO identifier: {wfo_id!r}")
        if not item_uri or not statement_uri or not isinstance(name, str) or not name.strip():
            raise ValueError("SPARQL returned an incomplete Wikidata statement")
        qid_match = QID_PATTERN.search(item_uri)
        statement_match = STATEMENT_PATTERN.search(statement_uri)
        if not qid_match or not statement_match:
            raise ValueError("SPARQL returned an unrecognized item or statement URI")

        qid = qid_match.group(1)
        statement_id = statement_match.group(1)
        mapping_key = (statement_id, wfo_id)
        entry = grouped.setdefault(
            mapping_key,
            {
                "wfo_id": wfo_id,
                "qid": qid,
                "name": name,
                "language_tag": language_tag,
                "rank": rank_uri.rsplit("#", 1)[-1] if rank_uri else "unknown",
                "references": [],
            },
        )
        if (
            entry["wfo_id"] != wfo_id
            or entry["qid"] != qid
            or entry["name"] != name
            or entry["language_tag"] != language_tag
        ):
            raise ValueError(f"Conflicting rows for Wikidata statement {statement_id}")
        reference = _reference_from_row(row)
        if reference and reference not in entry["references"]:
            entry["references"].append(reference)

    records: list[dict[str, Any]] = []
    for (statement_id, wfo_id), entry in sorted(grouped.items()):
        qid = entry["qid"]
        language_tag = entry["language_tag"]
        assertion_id = _assertion_id(statement_id, wfo_id)
        language: dict[str, str] = {
            "tag_status": "known" if language_tag else "undetermined"
        }
        if language_tag:
            language["bcp47"] = language_tag

        provenance: dict[str, Any] = {
            "provider": "Wikidata",
            "dataset": "Wikidata structured data",
            "dataset_release": "live query snapshot",
            "record_id": f"wikidata:{qid}#{statement_id}",
            "source_url": f"https://www.wikidata.org/wiki/{qid}",
            "retrieved_at": retrieved_at,
            "license": WIKIDATA_LICENSE,
            "license_url": WIKIDATA_LICENSE_URL,
            "attribution": "Wikidata contributors",
            "source_citation": (
                f"Wikidata item {qid}, taxon common name (P1843), "
                f"statement {statement_id}; retrieved {retrieved_at}."
            ),
            "source_statement_id": statement_id,
            "source_statement_rank": entry["rank"],
            "source_references": sorted(
                entry["references"],
                key=lambda reference: json.dumps(reference, sort_keys=True),
            ),
        }
        taxon = taxa_by_wfo_id[wfo_id]
        taxon_ref: dict[str, str] = {
            "provider": "World Flora Online",
            "taxon_id": wfo_id,
            "dataset_release": wfo_release,
            "scientific_name_at_source": taxon["scientific_name"],
            "relation_status": taxon["relation_status"],
        }
        if taxon["relation_status"] == "synonym":
            taxon_ref["accepted_taxon_id"] = taxon["accepted_taxon_id"]

        records.append(
            {
                "assertion_id": assertion_id,
                "taxon_ref": taxon_ref,
                "name": {"verbatim": entry["name"]},
                "language": language,
                "usage_type": "common",
                "evidence_class": "community_contributed",
                "review_status": "pending",
                "taxon_match": {
                    "method": "unresolved" if taxon["relation_status"] == "unlinked" else "stable_identifier",
                    "confidence": 0.0 if taxon["relation_status"] == "unlinked" else 1.0,
                    "notes": (
                        "Exact WFO name identifier found, but no accepted or synonym relationship exists in this snapshot."
                        if taxon["relation_status"] == "unlinked"
                        else "Exact Wikidata P7715 to WFO identifier match; no cross-source taxonomic reconciliation."
                    ),
                },
                "provenance": provenance,
                "notes": (
                    "Wikidata community assertion. A source reference may be attached, "
                    "but this record has not been independently reviewed by Leafy Open Knowledge."
                ),
            }
        )
    return records


def _fetch_sparql_json(
    query: str,
    *,
    timeout: int,
    max_retries: int,
    opener: Callable[..., Any],
    sleeper: Callable[[float], None],
) -> dict[str, Any]:
    """Send one WDQS v2 form request with an explicit server-side deadline."""
    if not 1 <= timeout <= 60:
        raise ValueError("WDQS timeout must be between 1 and 60 seconds")
    body = urlencode({"query": query, "timeout": f"{timeout}s"}).encode("utf-8")
    request = Request(
        _wdqs_endpoint(),
        data=body,
        headers={
            "Accept": "application/sparql-results+json",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "User-Agent": WDQS_USER_AGENT,
        },
        method="POST",
    )
    for attempt in range(max_retries + 1):
        try:
            with opener(request, timeout=timeout + 5) as response:
                if getattr(response, "status", 200) != 200:
                    raise RuntimeError(f"WDQS returned HTTP {response.status}")
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            # A 504 is normally a deterministic query-plan/deadline failure;
            # retrying the same expensive query only wastes the public budget.
            if error.code not in {429, 500, 502, 503} or attempt >= max_retries:
                raise
            retry_after = error.headers.get("Retry-After") if error.headers else None
            delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
            sleeper(min(delay, 60))
        except (URLError, TimeoutError):
            if attempt >= max_retries:
                raise
            sleeper(min(2 ** attempt, 60))
    raise RuntimeError("WDQS retry loop ended unexpectedly")


def fetch_sparql_batch(
    wfo_ids: list[str],
    *,
    timeout: int = 50,
    max_retries: int = 3,
    opener: Callable[..., Any] = urlopen,
    sleeper: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Fetch names first, then fetch references only for returned statements."""
    payload = _fetch_sparql_json(
        build_sparql_query(wfo_ids),
        timeout=timeout,
        max_retries=max_retries,
        opener=opener,
        sleeper=sleeper,
    )
    bindings = payload.get("results", {}).get("bindings", [])
    statement_uris = sorted({
        statement_uri
        for row in bindings
        if (statement_uri := _binding_value(row, "statement")) is not None
    })
    if not statement_uris:
        return payload

    references_by_statement: dict[str, list[dict[str, Any]]] = {}
    for statement_batch in _chunks(statement_uris, 250):
        sleeper(WDQS_MIN_REQUEST_INTERVAL_SECONDS)
        reference_payload = _fetch_sparql_json(
            build_sparql_reference_query(statement_batch),
            timeout=timeout,
            max_retries=max_retries,
            opener=opener,
            sleeper=sleeper,
        )
        for reference_row in reference_payload.get("results", {}).get("bindings", []):
            statement_uri = _binding_value(reference_row, "statement")
            if statement_uri:
                references_by_statement.setdefault(statement_uri, []).append(reference_row)

    combined: list[dict[str, Any]] = []
    for row in bindings:
        statement_uri = _binding_value(row, "statement")
        references = references_by_statement.get(statement_uri or "", [])
        if references:
            combined.extend({**row, **reference} for reference in references)
        else:
            combined.append(row)
    payload["results"]["bindings"] = combined
    return payload


def _decode_metadata_value(value: str) -> Any:
    """Decode JSON-encoded WFO metadata values while preserving plain text fields."""
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def import_wikidata_vernacular_names(
    database_path: str | Path,
    output_path: str | Path,
    *,
    batch_size: int = 500,
    delay_seconds: float = 2.0,
    max_batches: int | None = None,
    timeout: int = 50,
    overwrite: bool = False,
    resume: bool = False,
    fetcher: Callable[..., dict[str, Any]] = fetch_sparql_batch,
    sleeper: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Fetch WFO-linked P1843 claims with durable batch checkpoints and resume."""
    if not 1 <= batch_size <= 5000:
        raise ValueError("batch_size must be between 1 and 5000")
    if delay_seconds < 0 or not 1 <= timeout <= 60:
        raise ValueError("delay_seconds must be non-negative and timeout between 1 and 60 seconds")
    if max_batches is not None and max_batches < 1:
        raise ValueError("max_batches must be at least 1")
    if resume and overwrite:
        raise ValueError("resume and overwrite cannot be used together")

    database = Path(database_path)
    output = Path(output_path)
    if not database.is_file():
        raise FileNotFoundError(database)
    output.parent.mkdir(parents=True, exist_ok=True)
    report_path = output.with_suffix(output.suffix + ".report.json")
    partial_path = output.with_name(output.name + ".partial")
    state_path = output.with_name(output.name + ".state.json")

    if resume:
        if output.exists() or report_path.exists():
            raise FileExistsError(output if output.exists() else report_path)
        if not partial_path.is_file() or not state_path.is_file():
            raise FileNotFoundError("No resumable partial export and state file were found")
    else:
        if not overwrite and any(path.exists() for path in (output, report_path, partial_path, state_path)):
            existing = next(path for path in (output, report_path, partial_path, state_path) if path.exists())
            raise FileExistsError(existing)
    connection = sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)
    try:
        metadata = {
            row[0]: _decode_metadata_value(row[1])
            for row in connection.execute("SELECT key, value FROM dataset_metadata")
        }
        release = str(metadata.get("release", "unknown"))
        taxa_by_wfo_id = {
            row[0]: {
                "scientific_name": row[1],
                "relation_status": row[2],
                "accepted_taxon_id": row[3],
            }
            for row in connection.execute(
                """SELECT wfo_id, scientific_name, relation_status, accepted_taxon_id
                   FROM (
                       SELECT t.id AS wfo_id, n.scientific_name,
                              'accepted' AS relation_status, t.id AS accepted_taxon_id,
                              2 AS priority
                       FROM taxa t JOIN names n ON n.id = t.name_id
                       UNION ALL
                       SELECT s.name_id AS wfo_id, n.scientific_name,
                              'synonym' AS relation_status, s.taxon_id AS accepted_taxon_id,
                              1 AS priority
                       FROM synonyms s JOIN names n ON n.id = s.name_id
                       UNION ALL
                       SELECT n.id AS wfo_id, n.scientific_name,
                              'unlinked' AS relation_status, NULL AS accepted_taxon_id,
                              0 AS priority
                       FROM names n
                       WHERE NOT EXISTS (SELECT 1 FROM taxa t WHERE t.name_id = n.id)
                         AND NOT EXISTS (SELECT 1 FROM synonyms s WHERE s.name_id = n.id)
                   )
                   ORDER BY priority"""
            )
        }
    finally:
        connection.close()

    wfo_ids = sorted(taxa_by_wfo_id)
    batches = list(_chunks(wfo_ids, batch_size))
    if not resume and overwrite:
        for existing in (output, report_path, partial_path, state_path):
            existing.unlink(missing_ok=True)
    counts: Counter[str] = Counter()
    start_batch = 0

    if resume:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        expected = {
            "state_schema_version": 2,
            "output_name": output.name,
            "release": release,
            "batch_size": batch_size,
            "wfo_name_usages_available": len(wfo_ids),
        }
        for key, value in expected.items():
            if state.get(key) != value:
                raise ValueError(f"Resume state mismatch for {key}: {state.get(key)!r} != {value!r}")
        harvest_started_at = state.get("harvest_started_at")
        first_batch_retrieved_at = state.get("first_batch_retrieved_at")
        last_batch_retrieved_at = state.get("last_batch_retrieved_at")
        start_batch = int(state.get("next_batch_index", -1))
        output_bytes = int(state.get("output_bytes", -1))
        if (
            not isinstance(harvest_started_at, str)
            or not 0 <= start_batch <= len(batches)
            or output_bytes < 0
            or (start_batch > 0 and not isinstance(first_batch_retrieved_at, str))
            or (start_batch > 0 and not isinstance(last_batch_retrieved_at, str))
        ):
            raise ValueError("Resume state contains invalid progress metadata")
        if partial_path.stat().st_size < output_bytes:
            raise ValueError("Partial JSONL is shorter than its last durable checkpoint")
        with partial_path.open("r+b") as handle:
            handle.truncate(output_bytes)
            handle.flush()
            os.fsync(handle.fileno())
        saved_counts = state.get("counts", {})
        if not isinstance(saved_counts, dict):
            raise ValueError("Resume state contains invalid counters")
        counts.update(saved_counts)
    else:
        harvest_started_at = _utc_now()
        first_batch_retrieved_at = None
        last_batch_retrieved_at = None
        partial_path.write_bytes(b"")
        _write_json_atomic(
            state_path,
            {
                "state_schema_version": 2,
                "output_name": output.name,
                "release": release,
                "batch_size": batch_size,
                "wfo_name_usages_available": len(wfo_ids),
                "harvest_started_at": harvest_started_at,
                "first_batch_retrieved_at": first_batch_retrieved_at,
                "last_batch_retrieved_at": last_batch_retrieved_at,
                "next_batch_index": 0,
                "output_bytes": 0,
                "counts": {},
            },
        )

    stop_batch = len(batches) if max_batches is None else min(start_batch + max_batches, len(batches))
    with partial_path.open("a", encoding="utf-8", newline="\n") as handle:
        for batch_index in range(start_batch, stop_batch):
            payload = fetcher(batches[batch_index], timeout=timeout)
            batch_retrieved_at = _utc_now()
            if first_batch_retrieved_at is None:
                first_batch_retrieved_at = batch_retrieved_at
            last_batch_retrieved_at = batch_retrieved_at
            records = parse_sparql_results(payload, taxa_by_wfo_id, batch_retrieved_at, release)
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
                counts["assertions"] += 1
                counts["languages:" + record["language"].get("bcp47", "undetermined")] += 1
            counts["batches_completed"] += 1
            handle.flush()
            os.fsync(handle.fileno())
            _write_json_atomic(
                state_path,
                {
                    "state_schema_version": 2,
                    "output_name": output.name,
                    "release": release,
                    "batch_size": batch_size,
                    "wfo_name_usages_available": len(wfo_ids),
                    "harvest_started_at": harvest_started_at,
                    "first_batch_retrieved_at": first_batch_retrieved_at,
                    "last_batch_retrieved_at": last_batch_retrieved_at,
                    "next_batch_index": batch_index + 1,
                    "output_bytes": partial_path.stat().st_size,
                    "counts": dict(counts),
                },
            )
            if delay_seconds and batch_index + 1 < stop_batch:
                sleeper(delay_seconds)

    if stop_batch < len(batches):
        return {
            "status": "partial",
            "taxonomic_backbone": "World Flora Online",
            "taxonomic_backbone_release": release,
            "wfo_name_usages_available": len(wfo_ids),
            "batches_planned": len(batches),
            "batches_completed": counts["batches_completed"],
            "next_batch_index": stop_batch,
            "assertion_count": counts["assertions"],
            "harvest_started_at": harvest_started_at,
            "first_batch_retrieved_at": first_batch_retrieved_at,
            "last_batch_retrieved_at": last_batch_retrieved_at,
            "partial_output": partial_path.name,
            "resume_state": state_path.name,
            "resume_required": True,
        }

    report = {
        "report_schema_version": "1.0.0",
        "status": "complete",
        "provider": "Wikidata",
        "dataset": "Wikidata structured data",
        "license": WIKIDATA_LICENSE,
        "license_url": WIKIDATA_LICENSE_URL,
        "retrieved_at": last_batch_retrieved_at,
        "harvest_started_at": harvest_started_at,
        "first_batch_retrieved_at": first_batch_retrieved_at,
        "last_batch_retrieved_at": last_batch_retrieved_at,
        "taxonomic_backbone": "World Flora Online",
        "taxonomic_backbone_release": release,
        "identifier_property": "P7715",
        "vernacular_name_property": "P1843",
        "statement_policy": "Non-deprecated statements only; all imported records remain pending review.",
        "wfo_name_usages_available": len(wfo_ids),
        "accepted_name_usages_available": sum(
            1 for taxon in taxa_by_wfo_id.values() if taxon["relation_status"] == "accepted"
        ),
        "synonym_name_usages_available": sum(
            1 for taxon in taxa_by_wfo_id.values() if taxon["relation_status"] == "synonym"
        ),
        "unlinked_name_usages_available": sum(
            1 for taxon in taxa_by_wfo_id.values() if taxon["relation_status"] == "unlinked"
        ),
        "batches_planned": len(batches),
        "batches_completed": counts["batches_completed"],
        "assertion_count": counts["assertions"],
        "language_counts": dict(sorted(
            (key.removeprefix("languages:"), value)
            for key, value in counts.items() if key.startswith("languages:")
        )),
        "output": output.name,
        "limitations": [
            "Wikidata coverage is incomplete and community-maintained.",
            "P1843 values are not automatically expert-verified vernacular names.",
            "No language, geographic region or script is inferred when absent from source data.",
            "Taxon links are exact P7715 identifiers, not a cross-provider taxonomy reconciliation.",
        ],
    }
    _write_json_atomic(report_path, report)
    try:
        partial_path.replace(output)
    except Exception:
        report_path.unlink(missing_ok=True)
        raise
    state_path.unlink(missing_ok=True)
    return report