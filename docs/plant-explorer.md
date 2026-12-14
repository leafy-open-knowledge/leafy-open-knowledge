# Local plant explorer

The Leafy Open Knowledge explorer is a dependency-free web interface over a built World Flora Online (WFO) SQLite database and an optional local vernacular-name search index. It is designed for botanists, educators, plant enthusiasts and developers who want to inspect names, taxonomy and source evidence without writing SQL or Python.

## Requirements

- Python 3.10 or newer.
- A WFO database built from the pinned release. The current guide uses WFO Plant List 2026-06.
- The published Wikidata P1843/WFO vernacular release for common-name search.
- No Node.js, JavaScript package manager, external service or additional runtime dependency.

## Build the taxonomic database

Install the project, then fetch and build the pinned source:

```powershell
python -m pip install .
leafy-ok wfo fetch --cache-dir .\leafy-data\raw\wfo-2026-06
leafy-ok wfo build --archive .\leafy-data\raw\wfo-2026-06\wfo_plantlist_2026-06.zip --output E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3
```

See [the WFO backbone guide](wfo-backbone.md) for source checksums, attribution, licence and storage recommendations. Keep large source archives and generated databases outside the Git repository.

## Build the common-name search index

The full Wikidata P1843 corpus is published at `data/releases/wikidata-p1843-wfo-2026-06-full-v1/`.

Build a local SQLite index from its compressed JSONL:

```powershell
leafy-ok vernacular-index build `
  --input data/releases/wikidata-p1843-wfo-2026-06-full-v1/wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.gz `
  --output E:\Leafy-Open-Knowledge-Data\build\wikidata-p1843-wfo-2026-06.sqlite3

leafy-ok vernacular-index stats --database E:\Leafy-Open-Knowledge-Data\build\wikidata-p1843-wfo-2026-06.sqlite3
```

The builder validates every assertion against the published schema, rejects duplicate assertion IDs and duplicate statement-to-WFO mappings, preserves source references and language tags, and publishes the index atomically. It refuses to overwrite an existing index. The resulting SQLite database is a derived local search index; the compressed JSONL remains the canonical source artifact. Store the generated index outside Git.

## Start the explorer

Windows PowerShell:

```powershell
leafy-ok wfo explore `
  --database E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3 `
  --vernacular-database E:\Leafy-Open-Knowledge-Data\build\wikidata-p1843-wfo-2026-06.sqlite3
```

macOS / Linux:

```bash
leafy-ok wfo explore \
  --database "$HOME/.local/share/leafy-open-knowledge/build/wfo-2026-06.sqlite3" \
  --vernacular-database "$HOME/.local/share/leafy-open-knowledge/build/wikidata-p1843-wfo-2026-06.sqlite3"
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in a browser. Stop the local server with Ctrl+C.

## What is available

- Scientific-name prefix search.
- Common-name prefix search over the separately indexed P1843 corpus.
- Exact BCP 47 language-tag filtering; the interface never guesses a language or region.
- Explicit distinction between accepted names, synonyms and unlinked WFO name usages.
- Accepted taxon details, source-listed synonyms and the available parent path.
- Source citation, Wikidata record link, WFO identifier, source relation and reference count for each common-name assertion.
- Source release, record counts and licence information.
- Direct links to the corresponding WFO record.

The API is intentionally small:

- `GET /api/health`
- `GET /api/search?q=Quercus&limit=20`
- `GET /api/taxon?id=wfo-0000291202`
- `GET /api/languages`
- `GET /api/vernacular-search?q=Eiche&lang=de&limit=30`

## Evidence and uncertainty

All imported P1843 records are displayed as `community_contributed` and `pending`. A Wikidata reference is preserved evidence, not independent botanical or linguistic verification. Synonym-linked claims retain their original WFO name-usage identifier and accepted target. Unlinked claims remain visible as unlinked and are not assigned an invented accepted taxon.

A missing claim is not evidence that a language or community lacks a plant name. BCP 47 tags describe the source metadata; they are not a count of distinct language communities or proof of geographic usage. WFO accepted/synonym status is specific to the named WFO release.

## Local security

The databases are opened read-only. Search inputs are bounded and parameterized. The server binds to loopback addresses only; remote binding is rejected. It sends restrictive content-security and browser security headers and does not enable cross-origin access. No external API is called when searching the local indexes.

## Scope and limitations

Common-name search currently covers only the published Wikidata P1843 snapshot linked through exact WFO identifiers. It is not a complete global vernacular-name dictionary. Independent expert review, regional sources, fuzzy spelling, plant photographs, plant identification and diagnosis are not available in this explorer yet.

For reuse in code, the taxonomic and vernacular databases have read-only Python interfaces: `TaxonomyDatabase` and `VernacularDatabase`.
