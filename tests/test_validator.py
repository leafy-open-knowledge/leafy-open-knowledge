from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from leafy_open_knowledge.validator import load_schema, validate_file, validate_record

ROOT = Path(__file__).resolve().parents[1]


class ValidatorTests(unittest.TestCase):
    def test_schema_is_valid_json_schema(self) -> None:
        Draft202012Validator.check_schema(load_schema())

    def test_documented_example_is_valid(self) -> None:
        self.assertEqual(validate_file(ROOT / "examples/observation.example.json"), [])

    def test_not_assessed_record_is_valid(self) -> None:
        self.assertEqual(validate_file(ROOT / "examples/observation-insufficient-evidence.example.json"), [])

    def test_missing_required_timestamp_is_rejected(self) -> None:
        record = json.loads((ROOT / "examples/invalid-observation.example.json").read_text(encoding="utf-8"))
        self.assertTrue(any("observed_at" in error for error in validate_record(record)))

    def test_unknown_top_level_property_is_rejected(self) -> None:
        record = json.loads((ROOT / "examples/observation.example.json").read_text(encoding="utf-8"))
        record["diagnosis"] = "nutrient deficiency"
        self.assertTrue(any("Additional properties" in error for error in validate_record(record)))

    def test_packaged_schema_matches_public_schema(self) -> None:
        canonical = json.loads((ROOT / "schemas/v1/observation.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(canonical, load_schema())

    def test_invalid_json_file_returns_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broken = Path(directory) / "broken.json"
            broken.write_text("{not-json", encoding="utf-8")
            self.assertTrue(validate_file(broken))


if __name__ == "__main__":
    unittest.main()
