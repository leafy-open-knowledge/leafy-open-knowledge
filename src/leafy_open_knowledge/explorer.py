"""A dependency-free, loopback-only read-only web explorer for a WFO database."""

from __future__ import annotations

import ipaddress
import json
import mimetypes
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from leafy_open_knowledge.taxonomy_db import TaxonomyDatabase
from leafy_open_knowledge.vernacular_index import VernacularDatabase

_WEB_ROOT = Path(__file__).with_name("web")
_STATIC_FILES = {
    "/": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}
_WFO_ID = re.compile(r"^wfo-[A-Za-z0-9._:-]{1,64}$")


def _json_bytes(payload: object) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def make_handler(
    database_path: str | Path,
    vernacular_database_path: str | Path | None = None,
) -> type[BaseHTTPRequestHandler]:
    """Create an HTTP handler bound to read-only taxonomy and optional vernacular indexes."""

    resolved_database = Path(database_path).expanduser().resolve()
    if not resolved_database.is_file():
        raise FileNotFoundError(resolved_database)
    resolved_vernacular_database: Path | None = None
    if vernacular_database_path is not None:
        resolved_vernacular_database = Path(vernacular_database_path).expanduser().resolve()
        if not resolved_vernacular_database.is_file():
            raise FileNotFoundError(resolved_vernacular_database)

    class ExplorerHandler(BaseHTTPRequestHandler):
        server_version = "LeafyOpenKnowledge"
        sys_version = ""

        def end_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, payload: object) -> None:
            self._send(status, _json_bytes(payload), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            parsed = urlsplit(self.path)
            if parsed.path in _STATIC_FILES:
                self._serve_static(parsed.path)
                return
            if parsed.path == "/api/health":
                self._health()
                return
            if parsed.path == "/api/search":
                self._search(parse_qs(parsed.query, keep_blank_values=True))
                return
            if parsed.path == "/api/taxon":
                self._taxon(parse_qs(parsed.query, keep_blank_values=True))
                return
            if parsed.path == "/api/languages":
                self._languages()
                return
            if parsed.path == "/api/vernacular-search":
                self._vernacular_search(parse_qs(parsed.query, keep_blank_values=True))
                return
            self._send_json(404, {"error": "Not found"})

        def _serve_static(self, route: str) -> None:
            filename = _STATIC_FILES[route]
            path = (_WEB_ROOT / filename).resolve()
            if path.parent != _WEB_ROOT.resolve() or not path.is_file():
                self._send_json(404, {"error": "Not found"})
                return
            content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            self._send(200, path.read_bytes(), f"{content_type}; charset=utf-8")

        def _health(self) -> None:
            try:
                with TaxonomyDatabase(resolved_database) as database:
                    metadata = database.metadata()
                    counts = database.counts()
                vernacular = {"status": "not_configured"}
                if resolved_vernacular_database is not None:
                    with VernacularDatabase(resolved_vernacular_database) as names:
                        name_metadata = names.metadata()
                        vernacular = {
                            "status": "ready",
                            "counts": names.counts(),
                            "sources": names.sources(),
                            "evidence_class_counts": name_metadata.get(
                                "evidence_class_counts",
                                {name_metadata.get("evidence_class", "unknown"): names.counts()["assertions"]},
                            ),
                            "review_status_counts": name_metadata.get(
                                "review_status_counts",
                                {name_metadata.get("review_status", "unknown"): names.counts()["assertions"]},
                            ),
                        }
                self._send_json(200, {
                    "status": "ok",
                    "provider": metadata.get("provider", "World Flora Online"),
                    "source_title": metadata.get("source_title", metadata.get("title", "World Flora Online Plant List")),
                    "release": metadata.get("release", metadata.get("version", "unknown")),
                    "issued": metadata.get("issued"),
                    "license": metadata.get("license"),
                    "license_url": metadata.get("license_url"),
                    "source_url": metadata.get("source_url"),
                    "doi": metadata.get("zenodo_record_doi", metadata.get("doi")),
                    "counts": counts,
                    "vernacular": vernacular,
                })
            except (OSError, ValueError, sqlite3.Error):
                self._send_json(503, {"error": "A configured botanical database could not be read"})

        def _search(self, params: dict[str, list[str]]) -> None:
            query = params.get("q", [""])[0].strip()
            raw_limit = params.get("limit", ["20"])[0]
            if (
                len(query) < 2
                or len(query) > 120
                or "%" in query
                or "_" in query
                or any(ord(character) < 32 for character in query)
            ):
                self._send_json(400, {"error": "Enter 2–120 characters of a scientific name without wildcard characters."})
                return
            try:
                limit = int(raw_limit)
            except ValueError:
                self._send_json(400, {"error": "Limit must be an integer."})
                return
            if not 1 <= limit <= 50:
                self._send_json(400, {"error": "Limit must be between 1 and 50."})
                return
            try:
                with TaxonomyDatabase(resolved_database) as database:
                    results = database.search_names(query, limit=limit)
                self._send_json(200, {"query": query, "count": len(results), "results": results})
            except (OSError, ValueError, sqlite3.Error):
                self._send_json(400, {"error": "The scientific-name search could not be completed."})

        def _taxon(self, params: dict[str, list[str]]) -> None:
            taxon_id = params.get("id", [""])[0].strip()
            if not _WFO_ID.fullmatch(taxon_id):
                self._send_json(400, {"error": "A valid WFO identifier is required."})
                return
            try:
                with TaxonomyDatabase(resolved_database) as database:
                    taxon = database.get_taxon(taxon_id)
                    if taxon is None:
                        self._send_json(404, {"error": "Taxon not found in this WFO release."})
                        return
                    payload = {
                        "taxon": taxon,
                        "taxonomy_path": database.get_taxonomy_path(taxon_id),
                        "synonyms": database.get_synonyms(taxon_id, limit=100),
                    }
                self._send_json(200, payload)
            except (OSError, ValueError, sqlite3.Error):
                self._send_json(400, {"error": "The taxon record could not be read."})

        def _languages(self) -> None:
            if resolved_vernacular_database is None:
                self._send_json(503, {"error": "Vernacular search is not configured. Build an index and pass --vernacular-database."})
                return
            try:
                with VernacularDatabase(resolved_vernacular_database) as database:
                    languages = database.languages()
                self._send_json(200, {"languages": languages})
            except (OSError, ValueError, sqlite3.Error):
                self._send_json(503, {"error": "The vernacular index could not be read."})

        def _vernacular_search(self, params: dict[str, list[str]]) -> None:
            if resolved_vernacular_database is None:
                self._send_json(503, {"error": "Vernacular search is not configured. Build an index and pass --vernacular-database."})
                return
            query = params.get("q", [""])[0].strip()
            language_tag = params.get("lang", [""])[0].strip() or None
            source_provider = params.get("source", [""])[0].strip() or None
            raw_limit = params.get("limit", ["30"])[0]
            if language_tag is not None and not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", language_tag):
                self._send_json(400, {"error": "Language filter must be a valid BCP 47 language tag."})
                return
            if source_provider is not None and (
                len(source_provider) > 128
                or any(ord(character) < 32 for character in source_provider)
            ):
                self._send_json(400, {"error": "Source filter must contain at most 128 printable characters."})
                return
            try:
                limit = int(raw_limit)
            except ValueError:
                self._send_json(400, {"error": "Limit must be an integer."})
                return
            if not 1 <= limit <= 50:
                self._send_json(400, {"error": "Limit must be between 1 and 50."})
                return
            try:
                with VernacularDatabase(resolved_vernacular_database) as database:
                    results = database.search_names(
                        query,
                        language_tag=language_tag,
                        source_provider=source_provider,
                        limit=limit,
                    )
                self._send_json(200, {
                    "query": query,
                    "language_tag": language_tag,
                    "source_provider": source_provider,
                    "count": len(results),
                    "results": results,
                    "evidence_notice": "Each result preserves its source, source-scoped taxon identifier, evidence class and review status.",
                })
            except ValueError as error:
                self._send_json(400, {"error": str(error)})
            except (OSError, sqlite3.Error):
                self._send_json(503, {"error": "The vernacular search index could not be queried."})

        def log_message(self, format: str, *args: object) -> None:
            return

    return ExplorerHandler


def serve(
    database_path: str | Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    vernacular_database_path: str | Path | None = None,
) -> None:
    """Serve the explorer locally; remote network binding is intentionally disabled."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError as error:
        if host.lower() != "localhost":
            raise ValueError("The explorer only binds to localhost or a loopback IP address.") from error
    else:
        if not address.is_loopback or address.version != 4:
            raise ValueError("The explorer only binds to localhost or an IPv4 loopback address.")

    bind_host = "127.0.0.1" if host.lower() == "localhost" else host
    server = ThreadingHTTPServer(
        (bind_host, port),
        make_handler(database_path, vernacular_database_path=vernacular_database_path),
    )
    print(f"Leafy Open Knowledge explorer: http://{bind_host}:{server.server_address[1]}/")
    print("Read-only local mode. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nExplorer stopped.")
    finally:
        server.server_close()
