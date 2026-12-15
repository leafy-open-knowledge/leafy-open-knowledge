# Local plant explorer

The Leafy Open Knowledge explorer is a dependency-free web interface over a built World Flora Online (WFO) SQLite database and a source-aware vernacular-name search index. It is designed for botanists, educators, plant enthusiasts and developers who want to inspect names, taxonomy and source evidence without writing SQL or JavaScript.

## Requirements

- Python 3.10 or newer.
- A WFO database built from the pinned World Flora Online Plant List 2026-06 release.
- The published Wikidata P1843/WFO vernacular corpus.
- Optional: the published VASCAN v37.17 English/French vernacular release.
- No Node.js, JavaScript package manager or external runtime service.

Keep source archives and generated SQLite databases outside the Git repository.

## Build the taxonomic database

Install the project, then fetch and build the pinned WFO source:

\`\`\`powershell
python -m pip install .
$Data = Join-Path $HOME "Leafy-Open-Knowledge-Data"
$Cache = Join-Path $Data "raw/wfo-2026-06"
$Taxonomy = Join-Path $Data "build/wfo-2026-06.sqlite3"

leafy-ok wfo fetch --cache-dir $Cache
leafy-ok wfo build --archive (Join-Path $Cache "wfo_plantlist_2026-06.zip") --output $Taxonomy
leafy-ok wfo stats --database $Taxonomy
\`\`\`

See [the WFO backbone guide](wfo-backbone.md) for source checksums, attribution, licence and storage recommendations.

## Prepare the common-name corpus

The explorer combines source-preserving JSONL datasets into one SQLite search index. The index keeps each assertion's provider, dataset, release, licence, source-scoped taxon identifier, evidence class and review status. It does not merge provider taxonomies.

### Wikidata P1843

The full Wikidata P1843 corpus is published at:

\`data/releases/wikidata-p1843-wfo-2026-06-full-v1/wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.gz\`

It contains 278,174 community-contributed assertions linked to WFO 2026-06 name-usage identifiers. Every imported Wikidata assertion remains \`community_contributed\` and \`pending\` review.

### VASCAN v37.17

VASCAN adds a regional checklist with English and French vernacular names. Its published CC0 release is:

\`data/releases/vascan-2026-08-04-v1/vascan-2026-08-04-vernacular-v1.jsonl.gz\`

The source manifest pins the GBIF dataset key, DOI, release, CC0 licence evidence and archive checksum:

\`data/sources/vascan-2026-08-04.json\`

The release contains 32,976 unique source assertions associated with 9,197 VASCAN taxon IDs after one exact duplicate extension row is counted and skipped. VASCAN identifiers are not WFO identifiers. Synonym targets are preserved within the VASCAN release; no WFO crosswalk is inferred.

To reproduce the published VASCAN JSONL from the raw Darwin Core Archive, download the pinned source archive outside the repository and run:

\`\`\`powershell
$Data = Join-Path $HOME "Leafy-Open-Knowledge-Data"
$Archive = Join-Path $Data "sources/vascan/2026-08-04/dwca-vascan-v37.17.zip"
$Output = Join-Path $Data "exports/vascan-2026-08-04-vernacular-v1.jsonl"
New-Item -ItemType Directory -Force -Path (Split-Path $Archive) | Out-Null
curl.exe -fL "https://data.canadensys.net/ipt/archive.do?r=vascan" -o $Archive

leafy-ok vascan import-vernacular --archive $Archive --manifest data/sources/vascan-2026-08-04.json --output $Output
leafy-ok validate-vernacular $Output
\`\`\`

The importer verifies the pinned SHA-256, embedded EML title/date/CC0 declaration, Darwin Core layout, core links, source counts and each output assertion against the schema. It refuses to overwrite an existing output. If the provider publishes a new archive, the old manifest deliberately rejects it; review and pin the new release before importing.

The `validate-vernacular` and `coverage-vernacular` commands both accept plain UTF-8 JSONL and gzip-compressed JSONL (`.jsonl.gz`). They stream records without extracting the compressed corpus to disk.

### Combine sources and build the index

The following example creates a new compressed JSONL file on E: and then builds the SQLite index. It refuses to overwrite an existing combined export.

\`\`\`powershell
$Data = Join-Path $HOME "Leafy-Open-Knowledge-Data"
$Combined = Join-Path $Data "exports/vernacular-multisource-v1.jsonl.gz"
$Index = Join-Path $Data "build/vernacular-multisource-v1.sqlite3"
New-Item -ItemType Directory -Force -Path (Split-Path $Combined),(Split-Path $Index) | Out-Null

@'
import gzip, shutil
from pathlib import Path
sources = [
    Path("data/releases/wikidata-p1843-wfo-2026-06-full-v1/wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.gz"),
    Path("data/releases/vascan-2026-08-04-v1/vascan-2026-08-04-vernacular-v1.jsonl.gz"),
]
combined = Path("E:/Leafy-Open-Knowledge-Data/exports/vernacular-multisource-v1.jsonl.gz")
if combined.exists():
    raise SystemExit(f"Refusing to overwrite {combined}")
with combined.open("wb") as raw_output:
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw_output, mtime=0) as output:
        for source_path in sources:
            with gzip.open(source_path, "rb") as source:
                shutil.copyfileobj(source, output)
'@ | python -

leafy-ok vernacular-index build --input $Combined --output $Index
\`\`\`

The builder validates every assertion, rejects duplicate assertion IDs and duplicate source-statement-to-taxon mappings, preserves source references and publishes the index atomically. Index schema v2 records source summaries and evidence/review counts. It can still read earlier v1 indexes, but rebuild a new v2 index to use multi-source metadata and filters.

## Start the explorer

Windows PowerShell:

\`\`\`powershell
leafy-ok wfo explore --database (Join-Path $Data "build/wfo-2026-06.sqlite3") --vernacular-database $Index
\`\`\`

macOS / Linux:

\`\`\`bash
leafy-ok wfo explore \
  --database "$HOME/.local/share/leafy-open-knowledge/build/wfo-2026-06.sqlite3" \
  --vernacular-database "$HOME/.local/share/leafy-open-knowledge/build/vernacular-multisource-v1.sqlite3"
\`\`\`

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in a browser. Stop the local server with Ctrl+C.

## What is available

- Scientific-name prefix search.
- Common-name prefix search across every source in the configured index.
- Exact BCP 47 language-tag filtering.
- Source-provider filtering, so Wikidata and VASCAN assertions can be inspected separately.
- Explicit distinction between accepted names, synonyms and unlinked taxon usages within each source release.
- Source-specific taxon IDs, dataset release, preferred-name flag and available parent/taxon information.
- Source citation, record URL, licence, source references and review status.
- Accepted taxon details, source-listed synonyms and the available WFO parent path for WFO-linked assertions.
- Source release, record counts and licence summaries.

The API is intentionally small:

- \`GET /api/health\`
- \`GET /api/search?q=Quercus&limit=20\`
- \`GET /api/taxon?id=wfo-0000291202\`
- \`GET /api/languages\`
- \`GET /api/vernacular-search?q=Eiche&lang=de&source=VASCAN%20%2F%20Canadensys&limit=30\`

## Evidence and uncertainty

Wikidata assertions are displayed as \`community_contributed\` and \`pending\`. VASCAN records are displayed as \`source_attested\` and \`pending\`: they are published in a traceable institutional checklist, but have not yet passed Leafy's independent review process. Neither category is labelled expert-verified.

A source reference is preserved evidence, not proof that Leafy has independently verified a botanical or linguistic claim. VASCAN's \`isPreferredName\` flag is retained as a preference asserted by that source, not a universal language verdict. A source's dataset-level geographic scope is not treated as the usage location of every name.

A missing claim is not evidence that a language or community lacks a plant name. BCP 47 tags describe source metadata; they are not counts of distinct language communities or proof of geographic usage.

## Local security

The databases are opened read-only. Search inputs are bounded and parameterized. The server binds to loopback addresses only; remote binding is rejected. It sends restrictive content-security and browser security headers and does not enable cross-origin access. No external API is called when searching the local indexes.

## Scope and limitations

Wikidata common-name search currently covers the published P1843 snapshot linked through exact WFO identifiers. VASCAN covers a regional Canadian checklist, not a global flora. Together these sources are not a complete global vernacular-name dictionary. Independent expert review, additional regional sources, fuzzy spelling, plant photographs, plant identification and diagnosis are not available in this explorer yet.

For reuse in code, the taxonomic and vernacular databases have read-only Python interfaces: \`TaxonomyDatabase\` and \`VernacularDatabase\`.
