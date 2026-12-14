from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from leafy_open_knowledge.cli import main

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "vernacular" / "wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl"


class CoverageCliOutputTests(unittest.TestCase):
    def test_output_path_writes_report_without_dumping_large_json_to_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "coverage.json"
            stdout = io.StringIO()

            with redirect_stdout(stdout):
                exit_code = main(["coverage-vernacular", str(PILOT), "--output", str(output)])

            self.assertEqual(exit_code, 0)
            self.assertTrue(output.is_file())
            self.assertIn("WRITTEN:", stdout.getvalue())
            self.assertNotIn('"language_tag_counts"', stdout.getvalue())
            self.assertNotIn('"metrics"', stdout.getvalue())

    def test_without_output_path_prints_json_report(self) -> None:
        stdout = io.StringIO()

        with redirect_stdout(stdout):
            exit_code = main(["coverage-vernacular", str(PILOT)])

        self.assertEqual(exit_code, 0)
        self.assertIn('"metrics"', stdout.getvalue())
        self.assertIn('"language_tag_counts"', stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
