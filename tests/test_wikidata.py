from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs
from unittest.mock import patch

from leafy_open_knowledge.wikidata import (
    WDQS_ENDPOINTS,
    build_sparql_query,
    build_sparql_reference_query,
    fetch_sparql_batch,
    import_wikidata_vernacular_names,
    parse_sparql_results,
)
from leafy_open_knowledge.validator import validate_vernacular_jsonl_file, validate_vernacular_name

WFO_ID = "wfo-0000000001"
SYNONYM_WFO_ID = "wfo-0000000002"
UNLINKED_WFO_ID = "wfo-0000000003"
RETRIEVED = "2026-12-13T18:00:00Z"


def binding(value: str, language: str | None = None) -> dict[str, str]:
    result = {"type": "literal", "value": value}
    if language:
        result["xml:lang"] = language
    return result


def row(
    statement: str,
    name: str,
    language: str,
    reference: str | None = None,
    wfo_id: str = WFO_ID,
) -> dict:
    result = {
        "item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q123"},
        "wfo": binding(wfo_id),
        "statement": {"type": "uri", "value": f"http://www.wikidata.org/entity/statement/Q123-{statement}"},
        "name": binding(name, language),
        "rank": {"type": "uri", "value": "http://wikiba.se/ontology#NormalRank"},
    }
    if reference:
        result.update({
            "referenceNode": {"type": "uri", "value": f"http://www.wikidata.org/reference/{reference}"},
            "statedIn": {"type": "uri", "value": "http://www.wikidata.org/entity/Q567"},
            "referenceUrl": {"type": "uri", "value": f"https://example.org/{reference}"},
            "retrievedAt": binding("2024-01-01T00:00:00Z"),
        })
    return result


class WikidataImportTests(unittest.TestCase):
    def test_fetch_defaults_to_wdqs_v2_and_allows_explicit_v1_transition(self) -> None:
        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def read(self):
                return b'{"results":{"bindings":[]}}'

        captured = []

        def opener(request, timeout):
            captured.append((request.full_url, request.get_method(), request.headers, timeout, request.data))
            return Response()

        with patch.dict(os.environ, {"LEAFY_WDQS_ENDPOINT": "v2"}):
            result = fetch_sparql_batch([WFO_ID], max_retries=0, opener=opener)
        self.assertEqual(result, {"results": {"bindings": []}})
        self.assertEqual(captured[0][0], WDQS_ENDPOINTS["v2"])
        self.assertEqual(captured[0][1], "POST")
        self.assertIn("Leafy-Open-Knowledge/0.10.0", captured[0][2]["User-agent"])
        self.assertEqual(parse_qs(captured[0][4].decode("utf-8"))["timeout"], ["50s"])

        with patch.dict(os.environ, {"LEAFY_WDQS_ENDPOINT": "v1"}):
            fetch_sparql_batch([WFO_ID], max_retries=0, opener=opener)
        self.assertEqual(captured[1][0], WDQS_ENDPOINTS["v1"])

    def test_fetch_rejects_unrecognized_endpoint_selection(self) -> None:
        with patch.dict(os.environ, {"LEAFY_WDQS_ENDPOINT": "https://example.org/sparql"}):
            with self.assertRaisesRegex(ValueError, "LEAFY_WDQS_ENDPOINT"):
                fetch_sparql_batch([WFO_ID], max_retries=0, opener=lambda *args, **kwargs: self.fail("network call"))

    def test_fetch_does_not_retry_a_wdqs_504(self) -> None:
        calls = []

        def opener(request, timeout):
            calls.append(request)
            raise HTTPError(request.full_url, 504, "Gateway Timeout", {}, None)

        with self.assertRaises(HTTPError):
            fetch_sparql_batch(
                [WFO_ID],
                max_retries=3,
                opener=opener,
                sleeper=lambda delay: self.fail("unexpected retry"),
            )
        self.assertEqual(len(calls), 1)

    def test_fetch_separates_statement_and_reference_queries(self) -> None:
        statement_row = row("ABCDEF1234567890", "common oak", "en")
        statement_uri = statement_row["statement"]["value"]
        reference_row = {
            "statement": {"type": "uri", "value": statement_uri},
            "referenceNode": {"type": "uri", "value": "http://www.wikidata.org/reference/ref-one"},
            "statedIn": {"type": "uri", "value": "http://www.wikidata.org/entity/Q567"},
        }
        payloads = iter([
            {"results": {"bindings": [statement_row]}},
            {"results": {"bindings": [reference_row]}},
        ])
        requests = []

        class Response:
            status = 200

            def __init__(self, payload):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def read(self):
                return json.dumps(self.payload).encode("utf-8")

        def opener(request, timeout):
            requests.append(request)
            return Response(next(payloads))

        delays = []
        result = fetch_sparql_batch(
            [WFO_ID], max_retries=0, opener=opener, sleeper=delays.append
        )
        self.assertEqual(len(requests), 2)
        self.assertEqual(delays, [0.5])
        main_query = parse_qs(requests[0].data.decode("utf-8"))["query"][0]
        reference_query = parse_qs(requests[1].data.decode("utf-8"))["query"][0]
        self.assertNotIn("prov:wasDerivedFrom", main_query)
        self.assertIn("VALUES ?statement", reference_query)
        combined = result["results"]["bindings"]
        self.assertEqual(len(combined), 1)
        self.assertEqual(combined[0]["referenceNode"], reference_row["referenceNode"])

    def test_reference_query_accepts_uuid_statement_guids(self) -> None:
        statement_uri = (
            "http://www.wikidata.org/entity/statement/"
            "Q165145-00C2FA09-749B-482B-8842-2B32321FFCC0"
        )
        query = build_sparql_reference_query([statement_uri])
        self.assertIn(f"<{statement_uri}>", query)

    def test_reference_query_rejects_non_wikidata_statement_uris(self) -> None:
        with self.assertRaisesRegex(ValueError, "Invalid Wikidata statement"):
            build_sparql_reference_query(["https://example.org/statement/Q1-ABC"])

    def test_query_uses_exact_wfo_identifier_and_non_deprecated_p1843(self) -> None:
        query = build_sparql_query([WFO_ID])
        self.assertIn("wdt:P7715", query)
        self.assertIn("p:P1843", query)
        self.assertIn("wikibase:DeprecatedRank", query)
        self.assertIn(WFO_ID, query)
        self.assertNotIn("prov:wasDerivedFrom", query)

    def test_query_rejects_untrusted_wfo_identifiers(self) -> None:
        with self.assertRaisesRegex(ValueError, "Invalid WFO"):
            build_sparql_query(["not-a-wfo-id"])

    def test_parser_preserves_non_latin_name_language_and_all_references(self) -> None:
        payload = {"results": {"bindings": [
            row("ABCDEF1234567890", "дуб", "ru", "ref-one"),
            row("ABCDEF1234567890", "дуб", "ru", "ref-two"),
        ]}}
        mapping = {WFO_ID: {
            "scientific_name": "Quercus robur",
            "relation_status": "accepted",
            "accepted_taxon_id": WFO_ID,
        }}
        records = parse_sparql_results(payload, mapping, RETRIEVED, "2026-06")
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["name"]["verbatim"], "дуб")
        self.assertEqual(record["language"], {"bcp47": "ru", "tag_status": "known"})
        self.assertEqual(record["taxon_ref"]["taxon_id"], WFO_ID)
        self.assertEqual(record["taxon_ref"]["scientific_name_at_source"], "Quercus robur")
        self.assertEqual(record["taxon_ref"]["relation_status"], "accepted")
        self.assertEqual(record["evidence_class"], "community_contributed")
        self.assertEqual(record["review_status"], "pending")
        self.assertEqual(len(record["provenance"]["source_references"]), 2)
        self.assertEqual(record["provenance"]["source_statement_rank"], "NormalRank")

    def test_parser_preserves_synonym_identifier_and_accepted_target(self) -> None:
        payload = {"results": {"bindings": [
            row("ABCDEF1234567890", "pedunculate oak", "en", wfo_id=SYNONYM_WFO_ID)
        ]}}
        mapping = {SYNONYM_WFO_ID: {
            "scientific_name": "Quercus pedunculata",
            "relation_status": "synonym",
            "accepted_taxon_id": WFO_ID,
        }}
        record = parse_sparql_results(payload, mapping, RETRIEVED, "2026-06")[0]
        self.assertEqual(record["taxon_ref"]["taxon_id"], SYNONYM_WFO_ID)
        self.assertEqual(record["taxon_ref"]["relation_status"], "synonym")
        self.assertEqual(record["taxon_ref"]["accepted_taxon_id"], WFO_ID)
        record["taxon_ref"].pop("accepted_taxon_id")
        self.assertTrue(validate_vernacular_name(record))

    def test_parser_preserves_one_statement_mapped_to_accepted_and_synonym_wfo_ids(self) -> None:
        statement = "ABCDEF1234567890"
        payload = {"results": {"bindings": [
            row(statement, "oak name", "en", wfo_id=WFO_ID),
            row(statement, "oak name", "en", wfo_id=SYNONYM_WFO_ID),
        ]}}
        mapping = {
            WFO_ID: {
                "scientific_name": "Quercus robur",
                "relation_status": "accepted",
                "accepted_taxon_id": WFO_ID,
            },
            SYNONYM_WFO_ID: {
                "scientific_name": "Quercus pedunculata",
                "relation_status": "synonym",
                "accepted_taxon_id": WFO_ID,
            },
        }
        records = parse_sparql_results(payload, mapping, RETRIEVED, "2026-06")
        self.assertEqual(len(records), 2)
        self.assertEqual(len({record["assertion_id"] for record in records}), 2)
        self.assertEqual(
            {record["provenance"]["source_statement_id"] for record in records},
            {"Q123-" + statement},
        )
        self.assertEqual(
            {record["taxon_ref"]["taxon_id"] for record in records},
            {WFO_ID, SYNONYM_WFO_ID},
        )

    def test_parser_keeps_unlinked_wfo_name_as_unresolved(self) -> None:
        payload = {"results": {"bindings": [
            row("ABCDEF1234567890", "local oak name", "ar", wfo_id=UNLINKED_WFO_ID)
        ]}}
        mapping = {UNLINKED_WFO_ID: {
            "scientific_name": "Quercus localis",
            "relation_status": "unlinked",
            "accepted_taxon_id": None,
        }}
        record = parse_sparql_results(payload, mapping, RETRIEVED, "2026-06")[0]
        self.assertEqual(record["taxon_ref"]["relation_status"], "unlinked")
        self.assertNotIn("accepted_taxon_id", record["taxon_ref"])
        self.assertEqual(record["taxon_match"]["method"], "unresolved")
        self.assertEqual(record["taxon_match"]["confidence"], 0.0)

    def test_parser_accepts_uuid_statement_guid(self) -> None:
        payload = {"results": {"bindings": [
            row("00C2FA09-749B-482B-8842-2B32321FFCC0", "common oak", "en")
        ]}}
        mapping = {WFO_ID: {
            "scientific_name": "Quercus robur",
            "relation_status": "accepted",
            "accepted_taxon_id": WFO_ID,
        }}
        record = parse_sparql_results(payload, mapping, RETRIEVED, "2026-06")[0]
        self.assertEqual(
            record["provenance"]["source_statement_id"],
            "Q123-00C2FA09-749B-482B-8842-2B32321FFCC0",
        )

    def test_parser_rejects_unknown_wfo_mapping(self) -> None:
        payload = {"results": {"bindings": [row("ABCDEF1234567890", "oak", "en")]}}
        with self.assertRaisesRegex(ValueError, "unknown WFO"):
            parse_sparql_results(payload, {}, RETRIEVED, "2026-06")

    def test_import_writes_jsonl_and_auditable_report_from_mocked_batch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "wfo.sqlite3"
            connection = sqlite3.connect(database)
            connection.executescript("""
                CREATE TABLE dataset_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE names (id TEXT PRIMARY KEY, scientific_name TEXT NOT NULL);
                CREATE TABLE taxa (id TEXT PRIMARY KEY, name_id TEXT NOT NULL);
                CREATE TABLE synonyms (name_id TEXT NOT NULL, taxon_id TEXT NOT NULL);
            """)
            connection.execute("INSERT INTO dataset_metadata VALUES (?, ?)", ("release", "2026-06"))
            connection.execute(
                "INSERT INTO dataset_metadata VALUES (?, ?)",
                ("archive", json.dumps({"filename": "wfo_plantlist_2026-06.zip"})),
            )
            connection.execute("INSERT INTO names VALUES (?, ?)", ("name-1", "Quercus robur"))
            connection.execute("INSERT INTO names VALUES (?, ?)", (SYNONYM_WFO_ID, "Quercus pedunculata"))
            connection.execute("INSERT INTO names VALUES (?, ?)", (UNLINKED_WFO_ID, "Quercus localis"))
            connection.execute("INSERT INTO taxa VALUES (?, ?)", (WFO_ID, "name-1"))
            connection.execute("INSERT INTO synonyms VALUES (?, ?)", (SYNONYM_WFO_ID, WFO_ID))
            connection.commit()
            connection.close()
            output = root / "vernacular.jsonl"
            payload = {"results": {"bindings": [
                row("ABCDEF1234567890", "дуб", "ru", "ref-one"),
                row("ABCDEF1234567891", "pedunculate oak", "en", wfo_id=SYNONYM_WFO_ID),
                row("ABCDEF1234567892", "local oak name", "ar", wfo_id=UNLINKED_WFO_ID),
            ]}}
            report = import_wikidata_vernacular_names(
                database, output, batch_size=10, delay_seconds=0,
                fetcher=lambda batch, timeout: payload, sleeper=lambda delay: None,
            )
            self.assertEqual(report["assertion_count"], 3)
            self.assertEqual(report["taxonomic_backbone_release"], "2026-06")
            self.assertEqual(report["accepted_name_usages_available"], 1)
            self.assertEqual(report["synonym_name_usages_available"], 1)
            self.assertEqual(report["unlinked_name_usages_available"], 1)
            self.assertTrue(output.is_file())
            self.assertTrue(output.with_suffix(".jsonl.report.json").is_file())
            self.assertEqual(validate_vernacular_jsonl_file(output), [])
            records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            synonym_record = next(item for item in records if item["name"]["verbatim"] == "pedunculate oak")
            self.assertEqual(synonym_record["taxon_ref"]["accepted_taxon_id"], WFO_ID)
            unlinked_record = next(item for item in records if item["name"]["verbatim"] == "local oak name")
            self.assertEqual(unlinked_record["taxon_match"]["method"], "unresolved")

    def test_import_can_resume_after_a_bounded_batch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "wfo.sqlite3"
            connection = sqlite3.connect(database)
            connection.executescript("""
                CREATE TABLE dataset_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE names (id TEXT PRIMARY KEY, scientific_name TEXT NOT NULL);
                CREATE TABLE taxa (id TEXT PRIMARY KEY, name_id TEXT NOT NULL);
                CREATE TABLE synonyms (name_id TEXT NOT NULL, taxon_id TEXT NOT NULL);
            """)
            connection.execute("INSERT INTO dataset_metadata VALUES (?, ?)", ("release", "2026-06"))
            connection.execute(
                "INSERT INTO dataset_metadata VALUES (?, ?)",
                ("archive", json.dumps({"filename": "wfo_plantlist_2026-06.zip"})),
            )
            connection.execute("INSERT INTO names VALUES (?, ?)", ("name-1", "Quercus robur"))
            connection.execute("INSERT INTO names VALUES (?, ?)", (SYNONYM_WFO_ID, "Quercus pedunculata"))
            connection.execute("INSERT INTO taxa VALUES (?, ?)", (WFO_ID, "name-1"))
            connection.execute("INSERT INTO synonyms VALUES (?, ?)", (SYNONYM_WFO_ID, WFO_ID))
            connection.commit()
            connection.close()
            output = root / "resumable.jsonl"

            def fetch(batch, timeout):
                rows = []
                if WFO_ID in batch:
                    rows.append(row("ABCDEF1234567890", "дуб", "ru"))
                if SYNONYM_WFO_ID in batch:
                    rows.append(row("ABCDEF1234567891", "pedunculate oak", "en", wfo_id=SYNONYM_WFO_ID))
                return {"results": {"bindings": rows}}

            timestamps = [
                "2026-12-13T20:00:00Z",
                "2026-12-13T20:00:01Z",
                "2026-12-13T20:00:02Z",
            ]
            with patch("leafy_open_knowledge.wikidata._utc_now", side_effect=timestamps):
                partial = import_wikidata_vernacular_names(
                    database, output, batch_size=1, delay_seconds=0, max_batches=1,
                    fetcher=fetch, sleeper=lambda delay: None,
                )
                self.assertEqual(partial["status"], "partial")
                self.assertEqual(partial["harvest_started_at"], timestamps[0])
                self.assertEqual(partial["first_batch_retrieved_at"], timestamps[1])
                self.assertEqual(partial["last_batch_retrieved_at"], timestamps[1])
                state = json.loads(Path(str(output) + ".state.json").read_text(encoding="utf-8"))
                self.assertEqual(state["state_schema_version"], 2)
                self.assertFalse(output.exists())
                self.assertTrue(Path(str(output) + ".partial").is_file())
                complete = import_wikidata_vernacular_names(
                    database, output, batch_size=1, delay_seconds=0, resume=True,
                    fetcher=fetch, sleeper=lambda delay: None,
                )
            self.assertEqual(complete["status"], "complete")
            self.assertEqual(complete["assertion_count"], 2)
            self.assertEqual(complete["harvest_started_at"], timestamps[0])
            self.assertEqual(complete["first_batch_retrieved_at"], timestamps[1])
            self.assertEqual(complete["last_batch_retrieved_at"], timestamps[2])
            records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 2)
            self.assertEqual(
                {record["provenance"]["retrieved_at"] for record in records},
                {timestamps[1], timestamps[2]},
            )
            self.assertFalse(Path(str(output) + ".state.json").exists())
            self.assertEqual(validate_vernacular_jsonl_file(output), [])

    def test_import_refuses_to_overwrite_existing_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "wfo.sqlite3"
            connection = sqlite3.connect(database)
            connection.executescript("""
                CREATE TABLE dataset_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE names (id TEXT PRIMARY KEY, scientific_name TEXT NOT NULL);
                CREATE TABLE taxa (id TEXT PRIMARY KEY, name_id TEXT NOT NULL);
                CREATE TABLE synonyms (name_id TEXT NOT NULL, taxon_id TEXT NOT NULL);
            """)
            connection.commit()
            connection.close()
            output = root / "existing.jsonl"
            output.write_text("keep\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                import_wikidata_vernacular_names(database, output)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep\n")


if __name__ == "__main__":
    unittest.main()
