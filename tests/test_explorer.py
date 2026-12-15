from __future__ import annotations

import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

from leafy_open_knowledge.explorer import make_handler, serve
from leafy_open_knowledge.vernacular_index import build_vernacular_index
from leafy_open_knowledge.wfo import build_wfo_database

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_wfo import _make_archive


def _vernacular_assertion() -> dict:
    return {
        "assertion_id": "wikidata-p1843:fixture-one",
        "taxon_ref": {
            "provider": "World Flora Online",
            "taxon_id": "wfo-1",
            "dataset_release": "2026-06",
            "relation_status": "accepted",
            "scientific_name_at_source": "Rosa canina",
        },
        "name": {"verbatim": "Hunds-Rose"},
        "language": {"bcp47": "de", "tag_status": "known"},
        "usage_type": "common",
        "evidence_class": "community_contributed",
        "review_status": "pending",
        "provenance": {
            "provider": "Wikidata",
            "dataset": "Wikidata structured data",
            "record_id": "wikidata:Q123#Q123-ABCDEF1234567890",
            "retrieved_at": "2026-12-13T18:00:00Z",
            "license": "CC0 1.0 Universal",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "source_url": "https://www.wikidata.org/wiki/Q123",
            "source_citation": "Wikidata item Q123, taxon common name (P1843).",
            "source_statement_id": "Q123-ABCDEF1234567890",
            "source_references": [{"reference_node_id": "reference-one"}],
        },
    }



def _vascan_assertion() -> dict:
    return {
        "assertion_id": "vascan:fixture:rose",
        "taxon_ref": {
            "provider": "VASCAN",
            "taxon_id": "9880",
            "dataset_release": "v37.17",
            "relation_status": "accepted",
            "scientific_name_at_source": "Rosa canina",
        },
        "name": {"verbatim": "Églantier", "is_preferred": True},
        "language": {"bcp47": "fr", "tag_status": "known"},
        "usage_type": "common",
        "evidence_class": "source_attested",
        "review_status": "pending",
        "taxon_match": {"method": "source_native", "confidence": 1.0},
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


class ExplorerHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        archive = root / "wfo-fixture.zip"
        self.database_path = root / "wfo.sqlite3"
        _make_archive(archive)
        build_wfo_database(archive, self.database_path, verify_archive_checksum=False)

        vernacular_jsonl = root / "vernacular.jsonl"
        vernacular_jsonl.write_text(
            "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in (_vernacular_assertion(), _vascan_assertion())),
            encoding="utf-8",
        )
        self.vernacular_database_path = root / "vernacular.sqlite3"
        build_vernacular_index(vernacular_jsonl, self.vernacular_database_path)

        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(self.database_path, self.vernacular_database_path),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temporary.cleanup()

    def get_json(self, path: str) -> tuple[int, dict]:
        with urlopen(self.base_url + path, timeout=3) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_health_exposes_source_release_and_record_counts(self) -> None:
        status, payload = self.get_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["release"], "2026-06")
        self.assertEqual(payload["counts"]["names"], 6)
        self.assertEqual(payload["counts"]["taxa"], 4)
        self.assertEqual(payload["vernacular"]["status"], "ready")
        self.assertEqual(payload["vernacular"]["counts"]["assertions"], 2)
        self.assertEqual(len(payload["vernacular"]["sources"]), 2)
        self.assertEqual(payload["vernacular"]["evidence_class_counts"]["source_attested"], 1)

    def test_search_preserves_synonym_relation_and_accepted_target(self) -> None:
        status, payload = self.get_json("/api/search?q=" + quote("Rosa m"))
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 1)
        result = payload["results"][0]
        self.assertEqual(result["scientific_name"], "Rosa minor")
        self.assertEqual(result["relation_status"], "synonym")
        self.assertEqual(result["taxon_id"], "wfo-1")

    def test_taxon_detail_returns_hierarchy_and_synonyms(self) -> None:
        status, payload = self.get_json("/api/taxon?id=wfo-1")
        self.assertEqual(status, 200)
        self.assertEqual(payload["taxon"]["scientific_name"], "Rosa canina")
        self.assertEqual(
            [item["rank"] for item in payload["taxonomy_path"]],
            ["kingdom", "family", "genus", "species"],
        )
        self.assertEqual(payload["synonyms"][0]["scientific_name"], "Rosa minor")

    def test_vernacular_search_preserves_language_and_pending_evidence(self) -> None:
        status, payload = self.get_json("/api/vernacular-search?q=Hunds&lang=de")
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 1)
        result = payload["results"][0]
        self.assertEqual(result["name_verbatim"], "Hunds-Rose")
        self.assertEqual(result["language_tag"], "de")
        self.assertEqual(result["review_status"], "pending")
        self.assertEqual(result["evidence_class"], "community_contributed")
        self.assertEqual(result["source_provider"], "Wikidata")
        self.assertEqual(result["license_url"], "https://creativecommons.org/publicdomain/zero/1.0/")
        self.assertIn("preserves its source", payload["evidence_notice"])
        taxon_status, taxon_payload = self.get_json("/api/taxon?id=" + quote(result["taxon_id"]))
        self.assertEqual(taxon_status, 200)
        self.assertEqual(taxon_payload["taxon"]["scientific_name"], "Rosa canina")

    def test_source_filter_keeps_vascan_taxon_ids_source_scoped(self) -> None:
        status, payload = self.get_json(
            "/api/vernacular-search?q=%C3%89gl&lang=fr&source=VASCAN%20%2F%20Canadensys"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 1)
        result = payload["results"][0]
        self.assertEqual(result["name_verbatim"], "Églantier")
        self.assertEqual(result["taxon_provider"], "VASCAN")
        self.assertEqual(result["taxon_id"], "9880")
        self.assertEqual(result["source_provider"], "VASCAN / Canadensys")
        self.assertEqual(result["relation_status"], "accepted")
        self.assertTrue(result["is_preferred"])
        self.assertEqual(result["dataset_scope"], [
            "Canada", "Greenland", "Saint Pierre and Miquelon"
        ])

    def test_language_filter_endpoint_returns_bcp47_tags(self) -> None:
        status, payload = self.get_json("/api/languages")
        self.assertEqual(status, 200)
        self.assertEqual(payload["languages"], [
            {"language_tag": "de", "assertion_count": 1},
            {"language_tag": "fr", "assertion_count": 1},
        ])

    def test_invalid_queries_and_identifiers_are_rejected(self) -> None:
        for path in (
            "/api/search?q=x",
            "/api/search?q=Rosa&limit=1000",
            "/api/search?q=Rosa%25",
            "/api/search?q=Rosa_",
            "/api/taxon?id=../../etc/passwd",
            "/api/vernacular-search?q=Hunds&lang=bad_tag",
            "/api/vernacular-search?q=Hunds%25",
        ):
            with self.assertRaises(HTTPError) as raised:
                urlopen(self.base_url + path, timeout=3)
            self.assertEqual(raised.exception.code, 400)

    def test_unknown_taxon_returns_not_found(self) -> None:
        with self.assertRaises(HTTPError) as raised:
            urlopen(self.base_url + "/api/taxon?id=wfo-999", timeout=3)
        self.assertEqual(raised.exception.code, 404)

    def test_static_explorer_is_packaged_and_security_headers_are_present(self) -> None:
        with urlopen(self.base_url + "/", timeout=3) as response:
            html = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("Plant Explorer", html)
            self.assertIn("search-mode", html)
            self.assertIn("source-filter", html)
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        for asset in ("/styles.css", "/app.js"):
            with urlopen(self.base_url + asset, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertGreater(len(response.read()), 100)

    def test_remote_binding_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "loopback"):
            serve(self.database_path, host="0.0.0.0", port=8765)


if __name__ == "__main__":
    unittest.main()
