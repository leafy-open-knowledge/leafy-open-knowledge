from __future__ import annotations

import copy
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from leafy_open_knowledge.coverage import (
    _explicit_region_subtag,
    _explicit_script_subtag,
    build_vernacular_coverage_report,
    write_vernacular_coverage_report,
)
from leafy_open_knowledge.validator import (
    validate_vernacular_coverage_report_file,
    vernacular_coverage_schema_path,
)

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "vernacular" / "wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl"
PINNED_REPORT = ROOT / "data" / "vernacular" / "wikidata-p1843-wfo-2026-06-500-id-pilot.coverage.json"


class VernacularCoverageTests(unittest.TestCase):
    def test_pinned_pilot_coverage_is_reproducible(self) -> None:
        report = build_vernacular_coverage_report(PILOT)
        pinned = json.loads(PINNED_REPORT.read_text(encoding="utf-8"))
        self.assertEqual(report, pinned)
        self.assertEqual(report["metrics"]["assertion_count"], 715)
        self.assertEqual(report["metrics"]["taxa_with_assertions"], 98)
        self.assertEqual(report["metrics"]["language_tag_count"], 87)
        self.assertEqual(report["metrics"]["primary_language_subtag_count"], 79)
        self.assertEqual(report["metrics"]["explicit_region_subtag_count"], 7)
        self.assertEqual(report["explicit_region_subtag_counts"], {"CA": 2, "TW": 4, "US": 1})
        self.assertEqual(report["metrics"]["assertions_with_references"], 650)
        self.assertEqual(report["metrics"]["multi_mapped_statement_count"], 0)

    def test_coverage_report_schema_is_valid_and_packaged_copy_matches(self) -> None:
        public_schema = ROOT / "schemas" / "v1" / "vernacular-coverage-report.schema.json"
        packaged_schema = vernacular_coverage_schema_path()
        schema = json.loads(public_schema.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        self.assertEqual(
            hashlib.sha256(public_schema.read_bytes()).hexdigest(),
            hashlib.sha256(packaged_schema.read_bytes()).hexdigest(),
        )
        self.assertEqual(validate_vernacular_coverage_report_file(PINNED_REPORT), [])

    def test_report_writer_produces_the_same_deterministic_json(self) -> None:
        report = build_vernacular_coverage_report(PILOT)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "coverage.json"
            write_vernacular_coverage_report(report, output)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), report)

    def test_coverage_builder_reads_gzip_streams(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            compressed = Path(temporary) / "pilot.jsonl.gz"
            with gzip.open(compressed, "wt", encoding="utf-8", newline="") as handle:
                with PILOT.open("r", encoding="utf-8") as source:
                    handle.write(source.read())
            self.assertEqual(
                build_vernacular_coverage_report(compressed),
                build_vernacular_coverage_report(PILOT),
            )

    def test_script_subtags_are_not_inferred_from_language_defaults(self) -> None:
        self.assertEqual(_explicit_script_subtag("zh-hans"), "hans")
        self.assertEqual(_explicit_script_subtag("ms-arab"), "arab")
        self.assertIsNone(_explicit_script_subtag("ru"))
        self.assertIsNone(_explicit_script_subtag("en-us"))
        self.assertIsNone(_explicit_script_subtag("en-x-latn"))
        self.assertIsNone(_explicit_script_subtag("en-u-ca-latn"))

    def test_explicit_region_subtags_are_parsed_without_inference(self) -> None:
        self.assertEqual(_explicit_region_subtag("zh-hans-tw"), "TW")
        self.assertEqual(_explicit_region_subtag("es-419"), "419")
        self.assertEqual(_explicit_region_subtag("zh-cmn-hans-cn"), "CN")
        self.assertEqual(_explicit_region_subtag("fr-ca"), "CA")
        self.assertIsNone(_explicit_region_subtag("en"))
        self.assertIsNone(_explicit_region_subtag("en-x-us"))
        self.assertIsNone(_explicit_region_subtag("en-u-rg-uszzzz"))

    def test_one_statement_can_map_to_multiple_taxa_and_is_reported(self) -> None:
        first = json.loads(PILOT.read_text(encoding="utf-8").splitlines()[0])
        second = copy.deepcopy(first)
        second["assertion_id"] = "leafy:test:second-taxon-mapping"
        second["taxon_ref"]["taxon_id"] = "wfo-9999999999"
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "multi-mapped.jsonl"
            source.write_text(
                json.dumps(first, ensure_ascii=False) + "\n"
                + json.dumps(second, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            report = build_vernacular_coverage_report(source)
            self.assertEqual(report["metrics"]["assertion_count"], 2)
            self.assertEqual(report["metrics"]["taxa_with_assertions"], 2)
            self.assertEqual(report["metrics"]["multi_mapped_statement_count"], 1)

    def test_multisource_coverage_scopes_taxon_ids_and_statement_counts(self) -> None:
        wfo = json.loads(PILOT.read_text(encoding="utf-8").splitlines()[0])
        vascan = copy.deepcopy(wfo)
        vascan["assertion_id"] = "vascan:test:shared-id"
        vascan["taxon_ref"]["provider"] = "VASCAN"
        vascan["taxon_ref"]["taxon_id"] = wfo["taxon_ref"]["taxon_id"]
        vascan["taxon_ref"]["dataset_release"] = "v37.17"
        vascan["evidence_class"] = "source_attested"
        vascan["review_status"] = "pending"
        vascan["taxon_match"] = {
            "method": "source_native",
            "confidence": 1.0,
            "notes": "Native VASCAN relationship; no crosswalk is asserted.",
        }
        provenance = vascan["provenance"]
        provenance["provider"] = "VASCAN / Canadensys"
        provenance["dataset"] = "Database of Vascular Plants of Canada (VASCAN)"
        provenance["dataset_release"] = "v37.17"
        provenance["dataset_scope"] = ["Canada", "Greenland", "Saint Pierre and Miquelon"]
        provenance["license"] = "CC0 1.0 Universal"
        provenance["license_url"] = "https://creativecommons.org/publicdomain/zero/1.0/"
        provenance["source_url"] = "https://data.canadensys.net/vascan/taxon/9880"
        provenance["source_citation"] = "VASCAN source citation."
        provenance["source_references"] = [{"stated_in": "VASCAN source citation."}]
        provenance.pop("source_statement_id", None)
        provenance.pop("source_statement_rank", None)
        vascan["name"]["is_preferred"] = True

        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "multi-source.jsonl"
            source.write_text(
                json.dumps(wfo, ensure_ascii=False) + "\n"
                + json.dumps(vascan, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            report = build_vernacular_coverage_report(source)
            self.assertEqual(report["dataset"], "Multi-source vernacular-name assertions")
            self.assertEqual(report["metrics"]["assertion_count"], 2)
            self.assertEqual(report["metrics"]["taxa_with_assertions"], 2)
            self.assertEqual(report["metrics"]["multi_mapped_statement_count"], 0)
            self.assertEqual(len(report["taxonomic_backbones"]), 2)
            self.assertEqual(len(report["source_sets"]), 2)
            self.assertEqual(report["evidence_class_counts"]["source_attested"], 1)
            self.assertTrue(any("no cross-provider crosswalk" in item for item in report["limitations"]))
            taxon_keys = report["taxon_assertion_counts"]
            self.assertEqual(len(taxon_keys), 2)
            self.assertTrue(any(key.startswith("VASCAN|v37.17|") for key in taxon_keys))
            self.assertTrue(any(key.startswith("World Flora Online|") for key in taxon_keys))

    def test_duplicate_statement_to_taxon_mapping_is_rejected(self) -> None:
        first = json.loads(PILOT.read_text(encoding="utf-8").splitlines()[0])
        second = copy.deepcopy(first)
        second["assertion_id"] = "leafy:test:duplicate-mapping"
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "duplicate-mapping.jsonl"
            source.write_text(
                json.dumps(first, ensure_ascii=False) + "\n"
                + json.dumps(second, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate statement-to-taxon mapping"):
                build_vernacular_coverage_report(source)


if __name__ == "__main__":
    unittest.main()
