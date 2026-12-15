from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_crosswalk_release import _safe_filename, validate_release  # noqa: E402


class CrosswalkReleaseTests(unittest.TestCase):
    def test_artifact_names_cannot_escape_release_directory(self) -> None:
        self.assertTrue(_safe_filename("release-manifest.json"))
        self.assertFalse(_safe_filename("../outside.json"))
        self.assertFalse(_safe_filename("..\\outside.json"))

    def test_wfo_col_candidate_release_is_valid(self) -> None:
        release = ROOT / "data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1"
        self.assertEqual(validate_release(release), [])

    def test_vascan_three_source_candidate_release_is_valid(self) -> None:
        release = ROOT / "data/releases/vascan-wfo-col26-base-crosswalk-2026-12-15-pilot-v1"
        self.assertEqual(validate_release(release), [])

    def test_noncanonical_crlf_artifact_is_rejected(self) -> None:
        source = ROOT / "data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1"
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / source.name
            shutil.copytree(source, copied)
            readme = copied / "README.md"
            readme.write_bytes(readme.read_bytes().replace(b"\n", b"\r\n"))
            manifest_path = copied / "release-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["artifacts"]["README.md"] = hashlib.sha256(readme.read_bytes()).hexdigest()
            manifest_path.write_bytes((json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            names = list(dict.fromkeys(["README.md", "release-manifest.json"] + list(manifest["artifacts"])))
            sums = [f"{hashlib.sha256((copied / name).read_bytes()).hexdigest()}  {name}" for name in names]
            (copied / "SHA256SUMS.txt").write_bytes(("\n".join(sums) + "\n").encode("utf-8"))
            errors = validate_release(copied)
        self.assertTrue(any("non-canonical CRLF line endings" in error for error in errors))

    def test_tampered_artifact_is_rejected(self) -> None:
        source = ROOT / "data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1"
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / source.name
            shutil.copytree(source, copied)
            artifact = copied / "wfo-col26-base-crosswalk-review.csv"
            artifact.write_bytes(artifact.read_bytes() + b"tampered\n")
            errors = validate_release(copied)
        self.assertTrue(any("SHA-256 mismatch" in error or "SHA256SUMS mismatch" in error for error in errors))

    def test_review_state_cannot_be_promoted_in_candidate_release(self) -> None:
        source = ROOT / "data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1"
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / source.name
            shutil.copytree(source, copied)
            report_path = copied / "wfo-col26-base-crosswalk-review.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["records"][0]["review_status"] = "expert_verified"
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            manifest_path = copied / "release-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["artifacts"][report_path.name] = hashlib.sha256(report_path.read_bytes()).hexdigest()
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            sums_path = copied / "SHA256SUMS.txt"
            names = ["README.md", "release-manifest.json", report_path.name, "wfo-col26-base-crosswalk-review.csv"]
            sums_path.write_text("\n".join(f"{hashlib.sha256((copied / name).read_bytes()).hexdigest()}  {name}" for name in names) + "\n", encoding="utf-8")
            errors = validate_release(copied)
        self.assertTrue(any("not pending manual review" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
