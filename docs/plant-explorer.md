# Local plant explorer

The first Leafy Open Knowledge explorer is a small, dependency-free web interface over a built World Flora Online (WFO) SQLite database. It is designed for botanists, educators, curious plant enthusiasts and developers who want to inspect source records without writing SQL or Python.

## Requirements

- Python 3.10 or newer.
- A WFO database built from the pinned release. The current guide uses WFO Plant List 2026-06.
- No Node.js, JavaScript package manager, external service or additional runtime dependency.

## Build the database

Install the project, then fetch and build the pinned source:

```bash
python -m pip install .
leafy-ok wfo fetch --cache-dir ./leafy-data/raw/wfo-2026-06
leafy-ok wfo build --archive ./leafy-data/raw/wfo-2026-06/wfo_plantlist_2026-06.zip --output ./leafy-data/build/wfo-2026-06.sqlite3
```

See [the WFO backbone guide](wfo-backbone.md) for source checksums, attribution, licence and storage recommendations. Keep large source archives and generated databases outside the Git repository.

## Start the explorer

Windows PowerShell:

```powershell
leafy-ok wfo explore --database "$HOME\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3"
```

macOS / Linux:

```bash
leafy-ok wfo explore --database "$HOME/.local/share/leafy-open-knowledge/build/wfo-2026-06.sqlite3"
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in a browser. Stop the local server with Ctrl+C.

## What is available

- Scientific-name prefix search.
- Explicit distinction between accepted names, synonyms and unlinked name usages.
- Accepted taxon details, source-listed synonyms and the available parent path.
- Source release, record counts and licence information.
- Direct links to the corresponding WFO record.

The API is intentionally small:

- `GET /api/health`
- `GET /api/search?q=Quercus&limit=20`
- `GET /api/taxon?id=wfo-0000291202`

The database is opened read-only. Search inputs are bounded and parameterized. The server binds to loopback addresses only; remote binding is rejected. It sends restrictive content-security and browser security headers and does not enable cross-origin access.

## Scope and limitations

This initial explorer is not a global common-name search engine. The full Wikidata P1843 harvest is a separate, pending-review dataset and is not yet integrated into the WFO explorer. Common-name search, language and region filters, photographs, plant identification and diagnosis are not available here.

WFO accepted/synonym status is specific to the named WFO release. It should not be presented as a universal taxonomic consensus. An unlinked name usage is not automatically an invalid name. Missing records do not prove that a plant or vernacular name does not exist.

For reuse in code, the same database is available through the read-only `TaxonomyDatabase` Python interface. See the [README quick start](../README.md#try-the-plant-taxonomy-database).
