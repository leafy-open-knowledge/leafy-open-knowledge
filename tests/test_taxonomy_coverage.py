from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from leafy_open_knowledge.taxonomy_coverage import build_vernacular_taxonomy_coverage_report
from leafy_open_knowledge.validator import (
    validate_vernacular_taxonomy_coverage_report,
    vernacular_taxonomy_coverage_schema_path,
)

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "vernacular" / "wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl"


def _make_database(path: Path, *, cycle: bool = False) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE dataset_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE names (
                id TEXT PRIMARY KEY,
                scientific_name TEXT NOT NULL,
                rank TEXT NOT NULL
            );
            CREATE TABLE taxa (
                id TEXT PRIMARY KEY,
                parent_id TEXT NOT NULL,
                name_id TEXT NOT NULL
            );
            CREATE TABLE synonyms (
                name_id TEXT PRIMARY KEY,
                taxon_id TEXT NOT NULL
            );
            """
        )
        connection.execute("INSERT INTO dataset_metadata VALUES ('release', '2026-06')")
        names = [
            ("wfo-fam", "Rosaceae", "family"),
            ("wfo-gen", "Rosa", "genus"),
            ("wfo-acc", "Rosa canina", "species"),
            ("wfo-syn", "Rosa minor", "species"),
            ("wfo-unlinked", "Rosa incertae", "species"),
        ]
        connection.executemany("INSERT INTO names VALUES (?, ?, ?)", names)
        genus_parent = "wfo-acc" if cycle else "wfo-fam"
        species_parent = "wfo-gen"
        if cycle:
            species_parent = "wfo-gen"
        taxa = [
            ("wfo-fam", "", "wfo-fam"),
            ("wfo-gen", genus_parent, "wfo-gen"),
            ("wfo-acc", species_parent, "wfo-acc"),
        ]
        connection.executemany("INSERT INTO taxa VALUES (?, ?, ?)", taxa)
        connection.execute("INSERT INTO synonyms VALUES ('wfo-syn', 'wfo-acc')")
        connection.commit()
    finally:
        connection.close()


def _make_assertion(wfo_id: str, relation: str, language_tag: str) -> dict:
    record = json.loads(PILOT.read_text(encoding="utf-8").splitlines()[0])
    record = copy.deepcopy(record)
    record["assertion_id"] = f"taxonomy-coverage-test:{wfo_id}"
    record["taxon_ref"] = {
        "provider": "World Flora Online",
        "taxon_id": wfo_id,
        "dataset_release": "2026-06",
        "scientific_name_at_source": {
            "wfo-acc": "Rosa canina",
            "wfo-syn": "Rosa minor",
            "wfo-unlinked": "Rosa incertae",
        }[wfo_id],
        "relation_status": relation,
    }
    if relation == "synonym":
        record["taxon_ref"]["accepted_taxon_id"] = "wfo-acc"
    record["language"] = {"tag_status": "known", "bcp47": language_tag}
    return record


def _write_harvest(root: Path, records: list[dict], *, batch_size: int = 5) -> tuple[Path, Path]:
    output_name = "test-harvest.jsonl"
    partial = root / (output_name + ".partial")
    partial.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )
    state = {
        "state_schema_version": 2,
        "output_name": output_name,
        "release": "2026-06",
        "harvest_started_at": "2026-12-14T00:00:00Z",
        "first_batch_retrieved_at": "2026-12-14T00:00:01Z",
        "last_batch_retrieved_at": "2026-12-14T00:00:02Z",
        "batch_size": batch_size,
        "wfo_name_usages_available": 5,
        "next_batch_index": 1,
        "output_bytes": partial.stat().st_size,
        "counts": {"batches_completed": 1, "assertions": len(records)},
    }
    state_path = root / (output_name + ".state.json")
    state_path.write_text(json.dumps(state), encoding="utf-8")
    return partial, state_path


class VernacularTaxonomyCoverageTests(unittest.TestCase):
    def test_family_rank_and_language_coverage_use_unique_name_usage_denominators(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "wfo.sqlite3"
            _make_database(database)
            records = [
                _make_assertion("wfo-acc", "accepted", "fr"),
                _make_assertion("wfo-syn", "synonym", "zh-hans"),
                _make_assertion("wfo-unlinked", "unlinked", "en"),
            ]
            partial, state = _write_harvest(root, records)

            report = build_vernacular_taxonomy_coverage_report(
                partial, database, manifest_path=state
            )

            self.assertEqual(report["scope"]["queried_wfo_name_usages"], 5)
            self.assertEqual(report["metrics"]["assertion_count"], 3)
            self.assertEqual(report["metrics"]["unique_wfo_name_usages_with_assertions"], 3)
            self.assertEqual(report["metrics"]["family_mapped_scope_count"], 4)
            self.assertEqual(report["metrics"]["family_unmapped_scope_count"], 1)
            self.assertEqual(report["metrics"]["unique_asserted_name_usages_with_family"], 2)
            self.assertEqual(report["metrics"]["assertion_coverage_pct_of_scope"], 60.0)
            self.assertEqual(report["metrics"]["assertion_coverage_pct_of_family_mapped_scope"], 50.0)
            self.assertEqual(report["metrics"]["family_count_in_scope"], 1)
            self.assertEqual(report["metrics"]["family_count_with_assertions"], 1)
            self.assertEqual(report["harvest"]["manifest_type"], "resumable_state_v2")
            self.assertEqual(report["harvest"]["batches_completed"], 1)
            self.assertEqual(report["harvest"]["last_batch_retrieved_at"], "2026-12-14T00:00:02Z")

            family = report["family_counts"][0]
            self.assertEqual(family["family_name"], "Rosaceae")
            self.assertEqual(family["queried_wfo_name_usage_count"], 4)
            self.assertEqual(family["asserted_wfo_name_usage_count"], 2)
            self.assertEqual(family["assertion_count"], 2)
            self.assertEqual(family["coverage_pct"], 50.0)

            species = next(item for item in report["rank_counts"] if item["rank"] == "species")
            self.assertEqual(species["queried_wfo_name_usage_count"], 3)
            self.assertEqual(species["asserted_wfo_name_usage_count"], 3)
            self.assertEqual(species["coverage_pct"], 100.0)
            self.assertEqual(report["metrics"]["language_family_pair_count"], 2)
            self.assertEqual(validate_vernacular_taxonomy_coverage_report(report), [])

    def test_rejects_jsonl_outside_the_state_recorded_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "wfo.sqlite3"
            _make_database(database)
            records = [
                _make_assertion("wfo-unlinked", "unlinked", "en"),
            ]
            partial, state = _write_harvest(root, records, batch_size=4)
            with self.assertRaisesRegex(ValueError, "outside the queried prefix"):
                build_vernacular_taxonomy_coverage_report(
                    partial, database, manifest_path=state
                )

    def test_rejects_stale_or_mismatched_harvest_state(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "wfo.sqlite3"
            _make_database(database)
            partial, state = _write_harvest(
                root, [_make_assertion("wfo-acc", "accepted", "fr")]
            )
            payload = json.loads(state.read_text(encoding="utf-8"))
            payload["output_bytes"] += 1
            state.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "size does not match"):
                build_vernacular_taxonomy_coverage_report(
                    partial, database, manifest_path=state
                )

    def test_accepts_a_completed_harvest_report_as_scope_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "wfo.sqlite3"
            _make_database(database)
            records = [_make_assertion("wfo-acc", "accepted", "fr")]
            partial, _state = _write_harvest(root, records)
            final_jsonl = root / "test-harvest.jsonl"
            partial.replace(final_jsonl)
            manifest = root / "test-harvest.jsonl.report.json"
            manifest.write_text(json.dumps({
                "status": "complete",
                "output": final_jsonl.name,
                "taxonomic_backbone_release": "2026-06",
                "wfo_name_usages_available": 5,
                "batches_completed": 1,
                "batches_planned": 1,
                "assertion_count": 1,
                "harvest_started_at": "2026-12-14T00:00:00Z",
                "first_batch_retrieved_at": "2026-12-14T00:00:01Z",
                "last_batch_retrieved_at": "2026-12-14T00:00:02Z",
            }), encoding="utf-8")

            report = build_vernacular_taxonomy_coverage_report(
                final_jsonl, database, manifest_path=manifest
            )
            self.assertEqual(report["scope"]["queried_wfo_name_usages"], 5)
            self.assertEqual(report["metrics"]["assertion_count"], 1)
            self.assertEqual(report["harvest"]["manifest_type"], "completed_harvest_report")
            self.assertIn("covers every WFO name-usage identifier", report["limitations"][0])

    def test_rejects_cycles_in_wfo_parent_hierarchy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "wfo.sqlite3"
            _make_database(database, cycle=True)
            partial, state = _write_harvest(
                root, [_make_assertion("wfo-acc", "accepted", "fr")]
            )
            with self.assertRaisesRegex(ValueError, "Cycle detected"):
                build_vernacular_taxonomy_coverage_report(
                    partial, database, manifest_path=state
                )

    def test_schema_is_valid_and_packaged_copy_matches_public_copy(self) -> None:
        public_schema = ROOT / "schemas" / "v1" / "vernacular-taxonomy-coverage-report.schema.json"
        packaged_schema = vernacular_taxonomy_coverage_schema_path()
        schema = json.loads(public_schema.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        self.assertEqual(
            hashlib.sha256(public_schema.read_bytes()).hexdigest(),
            hashlib.sha256(packaged_schema.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
