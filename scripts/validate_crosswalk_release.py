from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_filename(value: Any) -> bool:
    return (
        isinstance(value, str)
        and value not in {"", ".", ".."}
        and "/" not in value
        and chr(92) not in value
        and Path(value).name == value
    )


def validate_release(release_dir: str | Path) -> list[str]:
    """Validate integrity and review-state invariants for a candidate crosswalk release."""
    root = Path(release_dir)
    errors: list[str] = []
    manifest_path = root / "release-manifest.json"
    if not manifest_path.is_file():
        return [f"Missing release manifest: {manifest_path}"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [f"Cannot read release manifest: {error}"]

    release_id = manifest.get("release_id")
    if release_id != root.name:
        errors.append("release_id does not match the release directory name")
    if manifest.get("status") != "pending_manual_review":
        errors.append("release status must remain pending_manual_review")
    if manifest.get("automatic_crosswalk_count") != 0:
        errors.append("automatic_crosswalk_count must be zero")
    candidate_count = manifest.get("candidate_record_count")
    if not isinstance(candidate_count, int) or candidate_count < 1:
        errors.append("candidate_record_count must be a positive integer")
    if not isinstance(manifest.get("sources"), dict) or not manifest["sources"]:
        errors.append("source metadata is missing")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict) or not artifacts:
        errors.append("manifest artifacts must be a non-empty object")
        artifacts = {}
    for name, expected in artifacts.items():
        if not _safe_filename(name):
            errors.append(f"unsafe artifact filename: {name!r}")
            continue
        path = root / name
        if not path.is_file():
            errors.append(f"missing artifact: {name}")
        elif _sha256(path) != expected:
            errors.append(f"artifact SHA-256 mismatch: {name}")
        elif path.suffix in {".md", ".json", ".csv", ".txt"} and b"\r\n" in path.read_bytes():
            errors.append(f"non-canonical CRLF line endings: {name}")

    sums_path = root / "SHA256SUMS.txt"
    checksums: dict[str, str] = {}
    if not sums_path.is_file():
        errors.append("missing SHA256SUMS.txt")
    else:
        for line_number, line in enumerate(sums_path.read_text(encoding="utf-8").splitlines(), 1):
            parts = line.split(maxsplit=1)
            if len(parts) != 2 or len(parts[0]) != 64:
                errors.append(f"invalid checksum line {line_number}")
                continue
            digest, name = parts
            if not _safe_filename(name):
                errors.append(f"unsafe checksum filename on line {line_number}")
                continue
            if name in checksums:
                errors.append(f"duplicate checksum entry: {name}")
                continue
            checksums[name] = digest
            path = root / name
            if not path.is_file():
                errors.append(f"checksum target is missing: {name}")
            elif _sha256(path) != digest:
                errors.append(f"SHA256SUMS mismatch: {name}")
    expected_sum_names = set(artifacts) | {"release-manifest.json"}
    if set(checksums) != expected_sum_names:
        errors.append("SHA256SUMS entries do not match manifest artifacts plus release-manifest.json")

    json_names = [name for name in artifacts if name.endswith(".json") and name != "release-manifest.json"]
    csv_names = [name for name in artifacts if name.endswith(".csv")]
    if len(json_names) != 1:
        errors.append("release must contain exactly one candidate report JSON artifact")
    if len(csv_names) != 1:
        errors.append("release must contain exactly one review CSV artifact")
    if len(json_names) != 1 or len(csv_names) != 1:
        return errors

    try:
        report = json.loads((root / json_names[0]).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        errors.append(f"cannot read candidate report JSON: {error}")
        return errors
    records = report.get("records")
    summary = report.get("summary")
    if not isinstance(records, list) or not isinstance(summary, dict):
        errors.append("candidate report must contain records and summary")
        return errors
    if len(records) != candidate_count:
        errors.append("candidate_record_count does not match report records")
    if summary.get("sample_size") != candidate_count:
        errors.append("summary sample_size does not match candidate_record_count")
    auto_count = summary.get("automatic_crosswalk_count", summary.get("automatic_crosswalks_created"))
    if auto_count != 0:
        errors.append("candidate report must declare zero automatic crosswalks")
    if len(report.get("errors", [])) != summary.get("api_errors", 0):
        errors.append("report API error list does not match summary api_errors")

    primary_key = "wfo_id" if records and "wfo_id" in records[0] else "vascan_taxon_id"
    identifiers = [record.get(primary_key) for record in records]
    if any(not isinstance(value, str) or not value for value in identifiers):
        errors.append(f"records must contain a non-empty {primary_key}")
    elif len(set(identifiers)) != len(identifiers):
        errors.append(f"duplicate source identifiers in {primary_key}")
    for index, record in enumerate(records):
        if record.get("review_status") != "pending_manual_review":
            errors.append(f"record {index} is not pending manual review")
        if record.get("automatic_crosswalk_created") is not False:
            errors.append(f"record {index} must not create an automatic crosswalk")

    for key in ("review_classes", "col_candidate_classes", "wfo_candidate_classes"):
        counts = summary.get(key)
        if isinstance(counts, dict) and sum(counts.values()) != candidate_count:
            errors.append(f"summary {key} does not add up to candidate_record_count")

    try:
        with (root / csv_names[0]).open("r", encoding="utf-8-sig", newline="") as stream:
            csv_records = list(csv.DictReader(stream))
    except (OSError, UnicodeError, csv.Error) as error:
        errors.append(f"cannot read review CSV: {error}")
        return errors
    if len(csv_records) != candidate_count:
        errors.append("review CSV row count does not match candidate_record_count")
    for index, record in enumerate(csv_records):
        if record.get("review_status") != "pending_manual_review":
            errors.append(f"CSV record {index} is not pending manual review")
        if record.get("review_decision", "") or record.get("reviewer", ""):
            errors.append(f"CSV record {index} contains a pre-filled review decision or reviewer")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate immutable candidate crosswalk research releases.")
    parser.add_argument("release", nargs="+", type=Path, help="one or more release directories")
    args = parser.parse_args()
    failed = False
    for release in args.release:
        errors = validate_release(release)
        if errors:
            failed = True
            print(f"FAIL {release}")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"OK {release}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
