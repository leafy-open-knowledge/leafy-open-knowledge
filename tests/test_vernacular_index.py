from __future__ import annotations

import gzip
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from leafy_open_knowledge.vernacular_index import VernacularDatabase, build_vernacular_index


def assertion(
    identifier: str,
    name: str,
    language_tag: str | None,
    *,
    taxon_id: str = "wfo-0000000001",
    relation_status: str = "accepted",
    accepted_taxon_id: str | None = None,
    statement_id: str | None = None,
) -> dict:
    taxon_ref = {
        "provider": "World Flora Online",
        "taxon_id": taxon_id,
        "dataset_release": "2026-06",
        "relation_status": relation_status,
        "scientific_name_at_source": "Quercus robur",
    }
    if accepted_taxon_id:
        taxon_ref["accepted_taxon_id"] = accepted_taxon_id
    language = {"tag_status": "known", "bcp47": language_tag} if language_tag else {
        "tag_status": "undetermined"
    }
    provenance = {
        "provider": "Wikidata",
        "dataset": "Wikidata structured data",
        "record_id": f"wikidata:Q123#{identifier}",
        "retrieved_at": "2026-12-13T18:00:00Z",
        "license": "CC0 1.0 Universal",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "source_url": "https://www.wikidata.org/wiki/Q123",
        "source_citation": f"Wikidata item Q123, statement {identifier}.",
        "source_references": [{"reference_node_id": "reference-one"}],
    }
    if statement_id:
        provenance["source_statement_id"] = statement_id
    return {
        "assertion_id": identifier,
        "taxon_ref": taxon_ref,
        "name": {"verbatim": name},
        "language": language,
        "usage_type": "common",
        "evidence_class": "community_contributed",
        "review_status": "pending",
        "provenance": provenance,
    }


def source_attested_assertion(identifier: str = "vascan:fixture:rose") -> dict:
    return {
        "assertion_id": identifier,
        "taxon_ref": {
            "provider": "VASCAN",
            "taxon_id": "9880",
            "dataset_release": "v37.17",
            "relation_status": "accepted",
            "scientific_name_at_source": "Rosa canina",
        },
        "name": {"verbatim": "Églantier", "is_preferred": True},
        "language": {"tag_status": "known", "bcp47": "fr"},
        "usage_type": "common",
        "evidence_class": "source_attested",
        "review_status": "pending",
        "taxon_match": {
            "method": "source_native",
            "confidence": 1.0,
            "notes": "Native VASCAN core-ID relationship; not a WFO crosswalk.",
        },
        "provenance": {
            "provider": "VASCAN / Canadensys",
            "dataset": "Database of Vascular Plants of Canada (VASCAN)",
            "dataset_release": "v37.17",
            "dataset_scope": ["Canada", "Greenland", "Saint Pierre and Miquelon"],
            "record_id": "vascan:fixture:9880:rose",
            "retrieved_at": "2026-12-14T17:16:31Z",
            "license": "CC0 1.0 Universal",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "source_url": "https://data.canadensys.net/vascan/taxon/9880",
            "source_citation": "VASCAN source citation for Rosa canina.",
            "source_references": [{"stated_in": "VASCAN source citation for Rosa canina."}],
            "attribution": "VASCAN / Canadensys.",
        },
    }


class VernacularIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "names.jsonl"
        self.output = self.root / "names.sqlite3"
        self.records = [
            assertion("assertion-de", "Weichhaariger Pippau", "de", statement_id="Q123-DE"),
            assertion(
                "assertion-zh",
                "纤细萎软紫菀",
                "zh",
                taxon_id="wfo-0000000002",
                relation_status="synonym",
                accepted_taxon_id="wfo-0000000001",
                statement_id="Q123-ZH",
            ),
            assertion(
                "assertion-unlinked",
                "蒙菊",
                "zh-hans",
                taxon_id="wfo-0000000003",
                relation_status="unlinked",
                statement_id="Q123-UNLINKED",
            ),
            assertion(
                "assertion-unknown",
                "Oak",
                None,
                statement_id="Q123-UNKNOWN",
            ),
        ]
        self.write_jsonl(self.source, self.records)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    @staticmethod
    def write_jsonl(path: Path, records: list[dict]) -> None:
        path.write_text(
            "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
            encoding="utf-8",
        )

    def build(self) -> dict:
        return build_vernacular_index(self.source, self.output, batch_size=1)

    def test_builds_searchable_index_and_preserves_pending_evidence(self) -> None:
        report = self.build()
        self.assertEqual(report["status"], "built")
        self.assertEqual(report["assertion_count"], 4)
        self.assertEqual(report["language_tag_count"], 3)
        self.assertEqual(report["unknown_language_count"], 1)
        self.assertTrue(self.output.is_file())

        with VernacularDatabase(self.output) as database:
            self.assertEqual(database.counts()["assertions"], 4)
            self.assertEqual(database.counts()["wfo_name_usages"], 3)
            german = database.search_names("WEICH", language_tag="de")
            self.assertEqual(german[0]["name_verbatim"], "Weichhaariger Pippau")
            self.assertEqual(german[0]["review_status"], "pending")
            self.assertEqual(german[0]["evidence_class"], "community_contributed")
            self.assertEqual(german[0]["source_reference_count"], 1)
            chinese = database.search_names("纤细", language_tag="zh")
            self.assertEqual(chinese[0]["relation_status"], "synonym")
            self.assertEqual(chinese[0]["accepted_taxon_id"], "wfo-0000000001")
            self.assertEqual(database.search_names("蒙菊")[0]["relation_status"], "unlinked")
            languages = {item["language_tag"]: item["assertion_count"] for item in database.languages()}
            self.assertEqual(languages, {"de": 1, "zh": 1, "zh-hans": 1})
            self.assertEqual(database.metadata()["source_provider"], "Wikidata")

    def test_combines_source_scoped_records_without_collapsing_taxon_ids(self) -> None:
        vascan = source_attested_assertion()
        self.write_jsonl(self.source, self.records + [vascan])
        report = self.build()
        self.assertEqual(report["assertion_count"], 5)
        self.assertEqual(report["unique_taxon_references"], 4)
        self.assertEqual(len(report["source_summaries"]), 2)
        self.assertEqual(report["evidence_class_counts"]["source_attested"], 1)
        self.assertEqual(report["review_status_counts"]["pending"], 5)

        with VernacularDatabase(self.output) as database:
            counts = database.counts()
            self.assertEqual(counts["taxon_references"], 4)
            self.assertNotIn("wfo_name_usages", counts)
            results = database.search_names(
                "Égl",
                language_tag="fr",
                source_provider="VASCAN / Canadensys",
            )
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["taxon_provider"], "VASCAN")
            self.assertEqual(results[0]["taxon_id"], "9880")
            self.assertEqual(results[0]["is_preferred"], True)
            self.assertEqual(results[0]["dataset_scope"], [
                "Canada", "Greenland", "Saint Pierre and Miquelon"
            ])
            self.assertEqual(results[0]["evidence_class"], "source_attested")
            self.assertIn("VASCAN / Canadensys", [item["provider"] for item in database.sources()])

    def test_reads_gzip_jsonl(self) -> None:
        compressed = self.root / "names.jsonl.gz"
        with gzip.open(compressed, "wt", encoding="utf-8") as handle:
            for record in self.records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        report = build_vernacular_index(compressed, self.output)
        self.assertEqual(report["assertion_count"], 4)

    def test_duplicate_assertion_id_is_rejected_without_publishing_database(self) -> None:
        duplicate = [self.records[0], dict(self.records[0])]
        self.write_jsonl(self.source, duplicate)
        with self.assertRaisesRegex(ValueError, "duplicate assertion_id"):
            self.build()
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_duplicate_statement_to_taxon_mapping_is_rejected(self) -> None:
        first = assertion("assertion-one", "Oak", "en", statement_id="Q123-SAME")
        second = assertion("assertion-two", "Common oak", "en", statement_id="Q123-SAME")
        self.write_jsonl(self.source, [first, second])
        with self.assertRaisesRegex(ValueError, "duplicate statement-to-taxon mapping"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_invalid_schema_record_is_rejected(self) -> None:
        broken = dict(self.records[0])
        broken["name"] = {"verbatim": ""}
        self.write_jsonl(self.source, [broken])
        with self.assertRaisesRegex(ValueError, "name/verbatim"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_existing_database_is_never_overwritten(self) -> None:
        self.output.write_bytes(b"keep this file")
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(self.output.read_bytes(), b"keep this file")

    def test_search_rejects_wildcards_and_invalid_limits(self) -> None:
        self.build()
        with VernacularDatabase(self.output) as database:
            for query in ("%", "Oak_"):
                with self.assertRaises(ValueError):
                    database.search_names(query)
            with self.assertRaises(ValueError):
                database.search_names("Oak", limit=101)

    def test_database_connection_is_read_only(self) -> None:
        self.build()
        with VernacularDatabase(self.output) as database:
            with self.assertRaises(sqlite3.OperationalError):
                database._connection.execute("DELETE FROM assertions")


if __name__ == "__main__":
    unittest.main()
