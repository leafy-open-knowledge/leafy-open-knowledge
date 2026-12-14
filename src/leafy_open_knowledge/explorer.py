"""A dependency-free, loopback-only read-only web explorer for a WFO database."""

from __future__ import annotations

import ipaddress
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from leafy_open_knowledge.taxonomy_db import TaxonomyDatabase

_WEB_ROOT = Path(__file__).with_name("web")
_STATIC_FILES = {
    "/": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}
_WFO_ID = re.compile(r"^wfo-[A-Za-z0-9._:-]{1,64}$")


def _json_bytes(payload: object) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def make_handler(database_path: str | Path) -> type[BaseHTTPRequestHandler]:
    """Create an HTTP handler bound to one read-only taxonomy database."""

    resolved_database = Path(database_path).expanduser().resolve()
    if not resolved_database.is_file():
        raise FileNotFoundError(resolved_database)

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
                })
            except (OSError, ValueError):
                self._send_json(503, {"error": "The taxonomy database could not be read"})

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
            except (OSError, ValueError):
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
            except (OSError, ValueError):
                self._send_json(400, {"error": "The taxon record could not be read."})

        def log_message(self, format: str, *args: object) -> None:
            return

    return ExplorerHandler


def serve(database_path: str | Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    """Serve the explorer locally; remote network binding is intentionally disabled."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError as error:
        if host.lower() != "localhost":
            raise ValueError("The explorer only binds to localhost or a loopback IP address.") from error
    else:
        if not address.is_loopback:
            raise ValueError("The explorer only binds to localhost or a loopback IP address.")

    bind_host = "127.0.0.1" if host.lower() == "localhost" else host
    server = ThreadingHTTPServer((bind_host, port), make_handler(database_path))
    print(f"Leafy Open Knowledge explorer: http://{bind_host}:{server.server_address[1]}/")
    print("Read-only local mode. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nExplorer stopped.")
    finally:
        server.server_close()
