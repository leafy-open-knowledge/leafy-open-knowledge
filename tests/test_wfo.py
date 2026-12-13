from __future__ import annotations

import csv
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from leafy_open_knowledge.taxonomy_db import TaxonomyDatabase
from leafy_open_knowledge.wfo import build_wfo_database, normalize_scientific_name

NAME_FIELDS = [
    "ID", "alternativeID", "basionymID", "scientificName", "authorship", "rank",
    "uninomial", "genus", "infragenericEpithet", "specificEpithet",
    "infraspecificEpithet", "code", "referenceID", "publishedInYear", "link",
]
TAXON_FIELDS = [
    "ID", "alternativeID", "nameID", "parentID", "accordingToID", "scrutinizer",
    "scrutinizerID", "scrutinizerDate", "referenceID", "extinct", "link",
]
SYNONYM_FIELDS = ["ID", "taxonID", "nameID", "accordingToID", "referenceID", "link"]
REFERENCE_FIELDS = ["ID", "citation", "link", "doi", "remarks"]
TYPE_FIELDS = ["ID", "nameID", "citation", "link"]


def _name(identifier: str, scientific_name: str, rank: str, genus: str = "") -> dict[str, str]:
    return {
        "ID": identifier,
        "alternativeID": "",
        "basionymID": "",
        "scientificName": scientific_name,
        "authorship": "L.",
        "rank": rank,
        "uninomial": "",
        "genus": genus,
        "infragenericEpithet": "",
        "specificEpithet": "",
        "infraspecificEpithet": "",
        "code": "botanical",
        "referenceID": "ref-1",
        "publishedInYear": "",
        "link": f"https://list.worldfloraonline.org/{identifier}",
    }


def _taxon(identifier: str, parent: str = "") -> dict[str, str]:
    return {
        "ID": identifier,
        "alternativeID": "",
        "nameID": identifier,
        "parentID": parent,
        "accordingToID": "",
        "scrutinizer": "",
        "scrutinizerID": "",
        "scrutinizerDate": "",
        "referenceID": "ref-1",
        "extinct": "false",
        "link": f"https://list.worldfloraonline.org/{identifier}-2026-06",
    }


def _write_tsv(archive: zipfile.ZipFile, filename: str, fields: list[str], rows: list[dict[str, str]]) -> None:
    from io import StringIO

    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    archive.writestr(filename, buffer.getvalue().encode("utf-8"))


def _make_archive(
    path: Path,
    *,
    bad_synonym_target: bool = False,
    bad_parent: bool = False,
    release: str = "2026-06 01",
) -> None:
    names = [
        _name("wfo-k", "Plantae", "kingdom"),
        _name("wfo-f", "Rosaceae", "family"),
        _name("wfo-g", "Rosa", "genus"),
        _name("wfo-1", "Rosa canina", "species", "Rosa"),
        _name("wfo-2", "Rosa minor", "species", "Rosa"),
        _name("wfo-3", "Rosa incertae", "species", "Rosa"),
    ]
    taxa = [
        _taxon("wfo-k"),
        _taxon("wfo-f", "wfo-k"),
        _taxon("wfo-g", "wfo-f"),
        _taxon("wfo-1", "missing-parent" if bad_parent else "wfo-g"),
    ]
    synonyms = [{
        "ID": "wfo-syn-2",
        "taxonID": "missing-taxon" if bad_synonym_target else "wfo-1",
        "nameID": "wfo-2",
        "accordingToID": "",
        "referenceID": "ref-1",
        "link": "https://list.worldfloraonline.org/wfo-syn-2",
    }]
    references = [{
        "ID": "ref-1",
        "citation": "Example botanical reference.",
        "link": "https://example.org/reference",
        "doi": "",
        "remarks": "",
    }]
    type_material = [{
        "ID": "https://example.org/type/1",
        "nameID": "wfo-1",
        "citation": "Example type specimen.",
        "link": "https://example.org/type/1",
    }]
    metadata = {
        "title": "World Flora Online Plant List 2026-06",
        "version": release,
        "issued": "2026-06-21",
        "doi": "10.5281/zenodo.7460141",
        "creator": [{"organisation": "World Flora Online"}],
        "editor": [{"given": "A"}, {"given": "B"}],
        "description": "Small test fixture.",
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        _write_tsv(archive, "name.tsv", NAME_FIELDS, names)
        _write_tsv(archive, "taxon.tsv", TAXON_FIELDS, taxa)
        _write_tsv(archive, "synonym.tsv", SYNONYM_FIELDS, synonyms)
        _write_tsv(archive, "reference.tsv", REFERENCE_FIELDS, references)
        _write_tsv(archive, "typematerial.tsv", TYPE_FIELDS, type_material)
        archive.writestr("metadata.json", json.dumps(metadata))


class WfoImportTests(unittest.TestCase):
    def test_scientific_name_normalization_preserves_punctuation(self) -> None:
        self.assertEqual(normalize_scientific_name("  ROSA   CANINA L. "), "rosa canina l.")
        self.assertEqual(normalize_scientific_name("Rosa × alba"), "rosa × alba")

    def test_builds_source_preserving_queryable_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "wfo-fixture.zip"
            database_path = root / "wfo.sqlite3"
            _make_archive(archive)

            report = build_wfo_database(
                archive,
                database_path,
                verify_archive_checksum=False,
            )

            self.assertTrue(database_path.is_file())
            self.assertEqual(report["record_counts"]["names"], 6)
            self.assertEqual(report["record_counts"]["taxa"], 4)
            self.assertEqual(report["record_counts"]["synonyms"], 1)
            self.assertEqual(report["record_counts"]["bibliographic_references"], 1)
            self.assertEqual(report["record_counts"]["type_material"], 1)
            self.assertEqual(report["integrity"]["names_without_relation"], 1)
            self.assertEqual(report["integrity"]["synonyms_missing_accepted_taxon"], 0)

            with TaxonomyDatabase(database_path) as database:
                self.assertEqual(database.counts()["names"], 6)
                metadata = database.metadata()
                self.assertEqual(metadata["provider"], "World Flora Online Consortium")
                self.assertEqual(metadata["license"], "CC0 1.0 Universal")
                self.assertEqual(metadata["release"], "2026-06")

                results = database.search_names("ROSA m")
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0]["scientific_name"], "Rosa minor")
                self.assertEqual(results[0]["relation_status"], "synonym")
                self.assertEqual(results[0]["taxon_id"], "wfo-1")

                taxon = database.get_taxon("wfo-1")
                self.assertEqual(taxon["scientific_name"], "Rosa canina")
                self.assertEqual(len(database.get_synonyms("wfo-1")), 1)

                path_records = database.get_taxonomy_path("wfo-1")
                self.assertEqual(
                    [item["rank"] for item in path_records],
                    ["kingdom", "family", "genus", "species"],
                )

    def test_rejects_missing_synonym_target_without_publishing_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "bad.zip"
            database_path = root / "should-not-exist.sqlite3"
            _make_archive(archive, bad_synonym_target=True)
            with self.assertRaisesRegex(RuntimeError, "synonyms_missing_accepted_taxon"):
                build_wfo_database(archive, database_path, verify_archive_checksum=False)
            self.assertFalse(database_path.exists())

    def test_reports_missing_parent_without_inventing_a_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "orphan-parent.zip"
            database_path = root / "wfo.sqlite3"
            _make_archive(archive, bad_parent=True)
            report = build_wfo_database(archive, database_path, verify_archive_checksum=False)
            self.assertEqual(report["integrity"]["taxa_missing_parent"], 1)
            self.assertIn("taxa_missing_parent=1", report["warnings"])
            with TaxonomyDatabase(database_path) as database:
                path_records = database.get_taxonomy_path("wfo-1")
                self.assertEqual([item["taxon_id"] for item in path_records], ["wfo-1"])

    def test_rejects_unexpected_release(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "wrong-release.zip"
            _make_archive(archive, release="2025-12 01")
            with self.assertRaisesRegex(RuntimeError, "release"):
                build_wfo_database(archive, root / "unused.sqlite3", verify_archive_checksum=False)

    def test_refuses_to_overwrite_existing_database_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.zip"
            database_path = root / "existing.sqlite3"
            _make_archive(archive)
            database_path.write_bytes(b"keep this file")
            with self.assertRaises(FileExistsError):
                build_wfo_database(archive, database_path, verify_archive_checksum=False)
            self.assertEqual(database_path.read_bytes(), b"keep this file")

    def test_search_rejects_empty_query_and_invalid_limit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.zip"
            database_path = root / "wfo.sqlite3"
            _make_archive(archive)
            build_wfo_database(archive, database_path, verify_archive_checksum=False)
            with TaxonomyDatabase(database_path) as database:
                with self.assertRaises(ValueError):
                    database.search_names("   ")
                with self.assertRaises(ValueError):
                    database.search_names("Rosa", 101)


if __name__ == "__main__":
    unittest.main()
