from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from leafy_open_knowledge.vascan import import_vascan_vernacular


_TITLE = "Database of Vascular Plants of Canada (VASCAN)"
_META = """<?xml version="1.0" encoding="UTF-8"?>
<archive xmlns="http://rs.tdwg.org/dwc/text/">
  <core rowType="http://rs.tdwg.org/dwc/terms/Taxon">
    <files><location>taxon.txt</location></files>
    <id index="0"/>
    <field index="1" term="http://rs.tdwg.org/dwc/terms/taxonID"/>
    <field index="2" term="http://rs.tdwg.org/dwc/terms/acceptedNameUsageID"/>
    <field index="3" term="http://rs.tdwg.org/dwc/terms/scientificName"/>
    <field index="4" term="http://rs.tdwg.org/dwc/terms/taxonomicStatus"/>
    <field index="5" term="http://rs.tdwg.org/dwc/terms/references"/>
    <field index="6" term="http://rs.tdwg.org/dwc/terms/bibliographicCitation"/>
  </core>
  <extension rowType="http://rs.gbif.org/terms/1.0/VernacularName">
    <files><location>vernacularname.txt</location></files>
    <coreid index="0"/>
    <field index="1" term="http://rs.tdwg.org/dwc/terms/vernacularName"/>
    <field index="2" term="http://rs.tdwg.org/dwc/terms/source"/>
    <field index="3" term="http://purl.org/dc/terms/language"/>
    <field index="4" term="http://rs.gbif.org/terms/1.0/isPreferredName"/>
  </extension>
</archive>
"""
_EML = f"""<?xml version="1.0" encoding="UTF-8"?>
<eml:eml xmlns:eml="eml://ecoinformatics.org/eml-2.1.1">
  <eml:dataset>
    <eml:title>{_TITLE}</eml:title>
    <eml:pubDate>2026-08-04</eml:pubDate>
    <eml:intellectualRights>This dataset is dedicated to the public domain under CC0 1.0 Universal.</eml:intellectualRights>
  </eml:dataset>
</eml:eml>
"""


class VascanImportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.archive = self.root / "vascan.zip"
        self.manifest = self.root / "manifest.json"
        self.output = self.root / "vernacular.jsonl"
        self.write_archive()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_archive(self, *, duplicate: bool = False, rights: str = "CC0 1.0 Universal") -> None:
        eml = _EML.replace("CC0 1.0 Universal", rights)
        taxa = [
            "id\ttaxonID\tacceptedNameUsageID\tscientificName\ttaxonomicStatus\treferences\tbibliographicCitation",
            "1\tVASCAN:1\tVASCAN:1\tRosa canina\taccepted\thttp://data.canadensys.net/vascan/taxon/1\tVASCAN taxon citation",
            "2\tVASCAN:2\tVASCAN:1\tRosa rubiginosa\tsynonym\thttp://data.canadensys.net/vascan/taxon/2\tVASCAN synonym citation",
        ]
        names = [
            "id\tvernacularName\tsource\tlanguage\tisPreferredName",
            "1\tÉglantier\tVASCAN bibliography https://doi.org/10.0000/example\tFR\ttrue",
            "2\tEglantier odorant\t\tFR\tfalse",
        ]
        if duplicate:
            names.append(names[-1])
        with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("meta.xml", _META)
            archive.writestr("eml.xml", eml)
            archive.writestr("taxon.txt", "\n".join(taxa) + "\n")
            archive.writestr("vernacularname.txt", "\n".join(names) + "\n")

        expected_assertions = 2
        expected_duplicates = 1 if duplicate else 0
        expected_taxa = 2
        manifest = {
            "schema_version": 1,
            "provider": "VASCAN",
            "title": _TITLE,
            "dataset_key": "3f8a1297-3259-4700-91fc-acc4170b27ce",
            "dataset_version": "v37.17",
            "published_at": "2026-08-04",
            "archive_sha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
            "license": "CC0 1.0 Universal",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "attribution": "VASCAN / Canadensys.",
            "citation": "VASCAN / Canadensys.",
            "dataset_scope": ["Canada"],
            "source_url_template": "https://data.canadensys.net/vascan/taxon/{taxon_id}",
            "expected_counts": {
                "taxon_records": 2,
                "vernacular_rows": 3 if duplicate else 2,
                "exact_duplicate_vernacular_rows": expected_duplicates,
                "unique_assertions": expected_assertions,
                "taxa_with_vernacular": expected_taxa,
            },
        }
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")

    def test_import_preserves_source_taxon_ids_language_and_preferred_flag(self) -> None:
        report = import_vascan_vernacular(
            self.archive,
            self.manifest,
            self.output,
            retrieved_at="2026-12-14T17:16:31Z",
        )
        self.assertEqual(report["assertion_count"], 2)
        self.assertEqual(report["duplicate_rows_skipped"], 0)
        records = [json.loads(line) for line in self.output.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(records[0]["taxon_ref"]["provider"], "VASCAN")
        self.assertEqual(records[0]["taxon_ref"]["taxon_id"], "VASCAN:1")
        self.assertEqual(records[0]["language"]["bcp47"], "fr")
        self.assertTrue(records[0]["name"]["is_preferred"])
        self.assertEqual(records[0]["evidence_class"], "source_attested")
        self.assertEqual(records[0]["review_status"], "pending")
        self.assertEqual(records[0]["provenance"]["dataset_scope"], ["Canada"])
        self.assertTrue(records[0]["provenance"]["source_url"].startswith("https://"))
        self.assertEqual(records[1]["taxon_ref"]["relation_status"], "synonym")
        self.assertEqual(records[1]["taxon_ref"]["accepted_taxon_id"], "VASCAN:1")

    def test_exact_duplicate_extension_rows_are_counted_and_skipped(self) -> None:
        self.write_archive(duplicate=True)
        report = import_vascan_vernacular(
            self.archive,
            self.manifest,
            self.output,
            retrieved_at="2026-12-14T17:16:31Z",
        )
        self.assertEqual(report["vernacular_rows"], 3)
        self.assertEqual(report["duplicate_rows_skipped"], 1)
        self.assertEqual(report["assertion_count"], 2)

    def test_wrong_archive_checksum_is_rejected_without_output(self) -> None:
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        manifest["archive_sha256"] = "0" * 64
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            import_vascan_vernacular(self.archive, self.manifest, self.output)
        self.assertFalse(self.output.exists())

    def test_non_cc0_embedded_rights_are_rejected(self) -> None:
        self.write_archive(rights="CC BY 4.0")
        with self.assertRaisesRegex(ValueError, "does not explicitly declare CC0"):
            import_vascan_vernacular(self.archive, self.manifest, self.output)
        self.assertFalse(self.output.exists())

    def test_existing_output_is_never_overwritten(self) -> None:
        self.output.write_text("keep this file", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            import_vascan_vernacular(self.archive, self.manifest, self.output)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "keep this file")


if __name__ == "__main__":
    unittest.main()
