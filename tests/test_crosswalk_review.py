from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from leafy_open_knowledge.cli import main
from leafy_open_knowledge.validator import (
    load_taxon_crosswalk_review_schema,
    validate_taxon_crosswalk_review,
)

ROOT = Path(__file__).resolve().parents[1]


def _review_record() -> dict:
    return {
        "schema_version": "1.0.0",
        "candidate_id": "illustrative-only:wfo-123:col-ABC",
        "source_records": [
            {
                "provider": "WFO",
                "dataset_release": "2026-06",
                "taxon_id": "wfo-123",
                "scientific_name": "Quercus examplea",
                "rank": "species",
                "source_status": "accepted",
            },
            {
                "provider": "Catalogue of Life",
                "dataset_release": "COL26 Base 317052",
                "taxon_id": "col-ABC",
                "scientific_name": "Quercus examplea",
                "rank": "species",
                "source_status": "accepted",
            },
        ],
        "first_review": {
            "reviewer_id": "reviewer-a",
            "reviewer_role": "Botanical taxonomist",
            "reviewed_at": "2026-12-15T10:00:00Z",
            "decision": "same_taxon_concept",
            "evidence_references": ["https://example.invalid/evidence-a"],
            "rationale": "Illustrative test fixture; no real taxonomic claim.",
        },
        "second_review": {
            "reviewer_id": "reviewer-b",
            "reviewer_role": "Botanical taxonomist",
            "reviewed_at": "2026-12-15T11:00:00Z",
            "decision": "same_taxon_concept",
            "evidence_references": ["https://example.invalid/evidence-b"],
            "rationale": "Independent illustrative test fixture; no real taxonomic claim.",
        },
    }


class TaxonCrosswalkReviewTests(unittest.TestCase):
    def test_published_example_is_valid(self) -> None:
        example = json.loads((ROOT / "examples/taxon-crosswalk-review.example.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_taxon_crosswalk_review(example), [])

    def test_schema_is_valid_and_matches_packaged_copy(self) -> None:
        public_path = ROOT / "schemas/v1/taxon-crosswalk-review.schema.json"
        packaged_path = ROOT / "src/leafy_open_knowledge/schemas/v1/taxon-crosswalk-review.schema.json"
        public_schema = json.loads(public_path.read_text(encoding="utf-8"))
        packaged_schema = json.loads(packaged_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(public_schema)
        self.assertEqual(public_schema, packaged_schema)
        self.assertEqual(packaged_schema, load_taxon_crosswalk_review_schema())

    def test_two_independent_matching_reviews_are_valid(self) -> None:
        self.assertEqual(validate_taxon_crosswalk_review(_review_record()), [])

    def test_schema_supports_future_providers_and_more_than_three_sources(self) -> None:
        record = _review_record()
        record["source_records"].extend([
            {
                "provider": "GBIF",
                "dataset_release": "future-checklist-release",
                "taxon_id": "gbif-789",
                "scientific_name": "Quercus examplea",
                "rank": "species",
                "source_status": "accepted",
            },
            {
                "provider": "Plants of the World Online",
                "dataset_release": "future-release",
                "taxon_id": "powo-456",
                "scientific_name": "Quercus examplea",
                "rank": "species",
                "source_status": "accepted",
            },
        ])
        self.assertEqual(validate_taxon_crosswalk_review(record), [])

    def test_crosswalk_requires_two_distinct_providers(self) -> None:
        record = _review_record()
        record["source_records"][1]["provider"] = "WFO"
        errors = validate_taxon_crosswalk_review(record)
        self.assertTrue(any("two distinct providers" in error for error in errors))

    def test_positive_decision_requires_second_review(self) -> None:
        record = _review_record()
        del record["second_review"]
        self.assertTrue(validate_taxon_crosswalk_review(record))

    def test_same_reviewer_cannot_supply_both_reviews(self) -> None:
        record = _review_record()
        record["second_review"]["reviewer_id"] = record["first_review"]["reviewer_id"]
        errors = validate_taxon_crosswalk_review(record)
        self.assertTrue(any("independent from first_review" in error for error in errors))

    def test_synonym_direction_must_reference_source_records(self) -> None:
        record = _review_record()
        direction = {
            "source_provider": "WFO",
            "source_dataset_release": "2026-06",
            "source_taxon_id": "wfo-123",
            "target_provider": "Catalogue of Life",
            "target_dataset_release": "COL26 Base 317052",
            "target_taxon_id": "col-ABC",
        }
        record["first_review"]["decision"] = "synonym_relationship"
        record["first_review"]["relationship_direction"] = direction
        record["second_review"]["decision"] = "synonym_relationship"
        record["second_review"]["relationship_direction"] = copy.deepcopy(direction)
        self.assertEqual(validate_taxon_crosswalk_review(record), [])
        record["second_review"]["relationship_direction"]["target_taxon_id"] = "not-in-source"
        errors = validate_taxon_crosswalk_review(record)
        self.assertTrue(any("target endpoint is not present" in error for error in errors))

    def test_disagreement_requires_an_explicit_unresolved_state(self) -> None:
        record = _review_record()
        record["second_review"]["decision"] = "different_concepts"
        self.assertTrue(any("required when the two independent reviews disagree" in error
                            for error in validate_taxon_crosswalk_review(record)))
        record["adjudication"] = {"status": "pending"}
        self.assertEqual(validate_taxon_crosswalk_review(record), [])

    def test_resolved_adjudication_requires_a_third_reviewer(self) -> None:
        record = _review_record()
        record["second_review"]["decision"] = "different_concepts"
        record["adjudication"] = {
            "status": "resolved",
            "adjudicator_id": "reviewer-a",
            "adjudicated_at": "2026-12-15T12:00:00Z",
            "decision": "same_taxon_concept",
            "evidence_references": ["https://example.invalid/adjudication"],
            "rationale": "Illustrative adjudication fixture only.",
        }
        errors = validate_taxon_crosswalk_review(record)
        self.assertTrue(any("independent from both prior reviewers" in error for error in errors))
        record["adjudication"]["adjudicator_id"] = "reviewer-c"
        self.assertEqual(validate_taxon_crosswalk_review(record), [])

    def test_abstention_is_valid_without_a_second_review(self) -> None:
        record = _review_record()
        record["first_review"]["decision"] = "insufficient_evidence"
        del record["second_review"]
        self.assertEqual(validate_taxon_crosswalk_review(record), [])

    def test_adjudication_cannot_be_marked_not_required_when_reviews_disagree(self) -> None:
        record = _review_record()
        record["second_review"]["decision"] = "different_concepts"
        record["adjudication"] = {"status": "not_required"}
        errors = validate_taxon_crosswalk_review(record)
        self.assertTrue(any("cannot be not_required" in error for error in errors))

    def test_cli_validates_a_review_json_file(self) -> None:
        record = _review_record()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "review.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            self.assertEqual(main(["validate-crosswalk-review", str(path)]), 0)

    def test_cli_rejects_an_invalid_review_json_file(self) -> None:
        record = _review_record()
        record["second_review"]["reviewer_id"] = record["first_review"]["reviewer_id"]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "review.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            self.assertEqual(main(["validate-crosswalk-review", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
