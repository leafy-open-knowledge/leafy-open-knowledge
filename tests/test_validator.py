from __future__ import annotations

import copy
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator
import leafy_open_knowledge.validator as validator_module
from leafy_open_knowledge.validator import (
    load_schema,
    load_taxon_corpus_schema,
    load_vernacular_name_schema,
    validate_file,
    validate_record,
    validate_taxon_corpus,
    validate_taxon_corpus_file,
    validate_vernacular_jsonl_file,
)

ROOT = Path(__file__).resolve().parents[1]
TAXON_CORPUS = ROOT / "data/taxa/catalogue-of-life-2026-11-20-xr.json"


class ValidatorTests(unittest.TestCase):
    def test_observation_schema_is_valid_json_schema(self) -> None:
        Draft202012Validator.check_schema(load_schema())

    def test_taxon_corpus_schema_is_valid_json_schema(self) -> None:
        Draft202012Validator.check_schema(load_taxon_corpus_schema())

    def test_vernacular_name_schema_is_valid_and_packaged(self) -> None:
        public_path = ROOT / "schemas/v1/vernacular-name.schema.json"
        packaged_path = ROOT / "src/leafy_open_knowledge/schemas/v1/vernacular-name.schema.json"
        public_schema = json.loads(public_path.read_text(encoding="utf-8"))
        packaged_schema = json.loads(packaged_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(public_schema)
        self.assertEqual(public_schema, packaged_schema)
        self.assertEqual(packaged_schema, load_vernacular_name_schema())

    def test_vernacular_name_requires_language_and_traceable_provenance(self) -> None:
        schema = json.loads((ROOT / "schemas/v1/vernacular-name.schema.json").read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        record = {
            "assertion_id": "wikidata:Q123:en",
            "taxon_ref": {"provider": "WFO", "taxon_id": "wfo-123", "dataset_release": "2026-06"},
            "name": {"verbatim": "Example common name"},
            "language": {"tag_status": "known", "bcp47": "en"},
            "usage_type": "common",
            "evidence_class": "attested",
            "review_status": "verified",
            "provenance": {
                "provider": "Example source",
                "dataset": "Example dataset",
                "record_id": "123",
                "retrieved_at": "2026-12-13T00:00:00Z",
                "license": "CC0"
            }
        }
        self.assertEqual(list(validator.iter_errors(record)), [])
        del record["provenance"]["record_id"]
        self.assertTrue(list(validator.iter_errors(record)))

    def test_machine_translated_name_cannot_be_marked_verified(self) -> None:
        schema = json.loads((ROOT / "schemas/v1/vernacular-name.schema.json").read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        record = {
            "assertion_id": "machine:1",
            "taxon_ref": {"provider": "WFO", "taxon_id": "wfo-123", "dataset_release": "2026-06"},
            "name": {"verbatim": "Translated plant name"},
            "language": {"tag_status": "known", "bcp47": "fr"},
            "usage_type": "common",
            "evidence_class": "machine_translated",
            "review_status": "verified",
            "provenance": {
                "provider": "Translation engine",
                "dataset": "Generated output",
                "record_id": "1",
                "retrieved_at": "2026-12-13T00:00:00Z",
                "license": "proprietary"
            }
        }
        self.assertTrue(list(validator.iter_errors(record)))

    def test_documented_observation_example_is_valid(self) -> None:
        self.assertEqual(validate_file(ROOT / "examples/observation.example.json"), [])

    def test_not_assessed_observation_is_valid(self) -> None:
        self.assertEqual(validate_file(ROOT / "examples/observation-insufficient-evidence.example.json"), [])

    def test_missing_observation_timestamp_is_rejected(self) -> None:
        record = json.loads((ROOT / "examples/invalid-observation.example.json").read_text(encoding="utf-8"))
        self.assertTrue(any("observed_at" in error for error in validate_record(record)))

    def test_unknown_observation_property_is_rejected(self) -> None:
        record = json.loads((ROOT / "examples/observation.example.json").read_text(encoding="utf-8"))
        record["diagnosis"] = "nutrient deficiency"
        self.assertTrue(any("Additional properties" in error for error in validate_record(record)))

    def test_packaged_observation_schema_matches_public_schema(self) -> None:
        canonical = json.loads((ROOT / "schemas/v1/observation.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(canonical, load_schema())

    def test_packaged_taxon_schema_matches_public_schema(self) -> None:
        canonical = json.loads((ROOT / "schemas/v1/taxon-corpus.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(canonical, load_taxon_corpus_schema())

    def test_invalid_observation_json_file_returns_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broken = Path(directory) / "broken.json"
            broken.write_text("{not-json", encoding="utf-8")
            self.assertTrue(validate_file(broken))

    def test_jsonl_validator_compiles_vernacular_schema_once_per_file(self) -> None:
        pilot = ROOT / "data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl"
        rows = pilot.read_text(encoding="utf-8").splitlines()[:2]
        self.assertEqual(len(rows), 2)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "two-assertions.jsonl"
            path.write_text("\n".join(rows) + "\n", encoding="utf-8")
            with patch.object(
                validator_module,
                "load_vernacular_name_schema",
                wraps=validator_module.load_vernacular_name_schema,
            ) as load_schema_mock:
                self.assertEqual(validate_vernacular_jsonl_file(path), [])
                load_schema_mock.assert_called_once()

    def test_jsonl_validator_reads_gzip_streams(self) -> None:
        pilot = ROOT / "data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl"
        rows = pilot.read_text(encoding="utf-8").splitlines()[:2]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "two-assertions.jsonl.gz"
            with gzip.open(path, "wt", encoding="utf-8", newline="") as handle:
                handle.write("\n".join(rows) + "\n")
            self.assertEqual(validate_vernacular_jsonl_file(path), [])

    def test_pinned_taxon_corpus_is_valid(self) -> None:
        self.assertEqual(validate_taxon_corpus_file(TAXON_CORPUS), [])

    def test_taxon_corpus_contains_the_five_pinned_species(self) -> None:
        corpus = json.loads(TAXON_CORPUS.read_text(encoding="utf-8"))
        names = {record["scientific_name"] for record in corpus["records"]}
        self.assertEqual(
            names,
            {
                "Olea europaea",
                "Quercus ilex",
                "Lavandula angustifolia",
                "Pinus pinea",
                "Salvia rosmarinus",
            },
        )
        self.assertTrue(all(record["taxonomic_status"] == "accepted" for record in corpus["records"]))
        self.assertTrue(all(record["rank"] == "species" for record in corpus["records"]))

    def test_taxon_corpus_rejects_a_synonym_status(self) -> None:
        corpus = json.loads(TAXON_CORPUS.read_text(encoding="utf-8"))
        corpus["records"][0]["taxonomic_status"] = "synonym"
        self.assertTrue(validate_taxon_corpus(corpus))

    def test_taxon_corpus_rejects_duplicate_taxon_ids(self) -> None:
        corpus = json.loads(TAXON_CORPUS.read_text(encoding="utf-8"))
        corpus["records"].append(copy.deepcopy(corpus["records"][0]))
        errors = validate_taxon_corpus(corpus)
        self.assertTrue(any("duplicate identifier" in error for error in errors))

    def test_taxon_corpus_rejects_a_mismatched_terminal_classification(self) -> None:
        corpus = json.loads(TAXON_CORPUS.read_text(encoding="utf-8"))
        corpus["records"][0]["classification"][-1]["name"] = "Olea falsa"
        errors = validate_taxon_corpus(corpus)
        self.assertTrue(any("terminal name" in error for error in errors))

    def test_taxon_corpus_requires_kingdom_family_and_genus(self) -> None:
        corpus = json.loads(TAXON_CORPUS.read_text(encoding="utf-8"))
        corpus["records"][0]["classification"] = [
            item for item in corpus["records"][0]["classification"] if item["rank"] != "family"
        ]
        errors = validate_taxon_corpus(corpus)
        self.assertTrue(any("kingdom, family and genus" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
