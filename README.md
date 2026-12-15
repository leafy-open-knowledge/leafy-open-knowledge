# Leafy Open Knowledge

**Open, provenance-aware botanical knowledge for software, research, and education.**

Leafy Open Knowledge is an independent open-source project for describing botanical observations, taxonomic references and multilingual plant names in a structured, traceable, uncertainty-aware way.

Its central principle: **record what was observed, distinguish it from what is inferred, and make uncertainty explicit.**

## Why

Botanical information is fragmented across taxonomic backbones, national floras, language resources, scientific literature and community knowledge. Names vary by authority, language, region and time. A useful global resource must preserve those differences instead of flattening them into one supposedly universal answer.

Leafy Open Knowledge provides:
- A versioned data model for botanical observations.
- A source-pinned Catalogue of Life reference snapshot.
- A reproducible, queryable World Flora Online plant taxonomy import.
- A language-aware schema for sourced vernacular-name assertions.
- Reproducible coverage reports by language, script, taxonomic family and rank, tied to exact harvest manifests.
- A dependency-free local plant explorer for scientific-name and common-name search, BCP 47 language filters, taxonomic paths and source-level evidence.
- Explicit provenance, source releases, identifiers and licence metadata.
- A separation between observations, interpretations, hypotheses and taxonomic concepts.
- Explicit uncertainty and a valid way to abstain when evidence is insufficient.

## Project status

**Early-stage open data tooling and specification.** The observation and taxon schemas are versioned, and the WFO 2026-06 SQLite backbone is reproducible and queryable. A full Wikidata P1843 harvest has traversed all 1,663,770 WFO name-usage identifiers, yielding 278,174 community-contributed assertions across 354 BCP 47 tags; 100,613 WFO name usages have at least one assertion. A second, independently licensed source adapter now imports 32,976 VASCAN English/French assertions across 9,197 source taxon IDs under CC0 1.0. VASCAN identifiers remain separate from WFO identifiers, and its records are marked `source_attested` and pending Leafy review. The Wikidata harvest is packaged in `data/releases/wikidata-p1843-wfo-2026-06-full-v1/`; the VASCAN source manifest and reproducible importer are in `data/sources/`. Independent expert review, broader source coverage and representative global language coverage remain incomplete. This is not yet a comprehensive or expert-validated multilingual plant-name dataset. A first 100-name WFO-Catalogue of Life Base candidate-matching pilot is also published in `data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1/`; it creates zero automatic crosswalks and keeps all candidates pending manual review. Contributors can use the [botanical review guide](docs/crosswalk-review-guide.md) and [review CSV template](docs/templates/crosswalk-review-template.csv) to assess candidates without collapsing source concepts. A second, regional three-source pilot compares 100 accepted VASCAN species across 10 families with WFO and COL Base in `data/releases/vascan-wfo-col26-base-crosswalk-2026-12-15-pilot-v1/`; it also creates zero automatic crosswalks.

## Quick start

Python 3.10 or newer.

    python -m pip install -e ".[dev]"
    pytest
    leafy-ok validate examples/observation.example.json
    leafy-ok validate-taxa data/taxa/catalogue-of-life-2026-11-20-xr.json
    leafy-ok validate-crosswalk-review path/to/review.json
    leafy-ok validate-vernacular data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl
    leafy-ok coverage-vernacular data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl --output coverage-report.json
    leafy-ok validate-coverage coverage-report.json

Review packet example: `examples/taxon-crosswalk-review.example.json`.

## Try the plant taxonomy database

The WFO backbone is downloaded and built locally; the large source archive and SQLite database are not stored in Git. After installing the package, choose a data directory outside the repository so datasets do not clutter your clone.

**Windows (PowerShell):**

```powershell
$Data = Join-Path $HOME "Leafy-Open-Knowledge-Data"
$Cache = Join-Path $Data "raw\wfo-2026-06"
$Database = Join-Path $Data "build\wfo-2026-06.sqlite3"

leafy-ok wfo fetch --cache-dir $Cache
leafy-ok wfo build --archive (Join-Path $Cache "wfo_plantlist_2026-06.zip") --output $Database
leafy-ok wfo stats --database $Database
leafy-ok wfo search --database $Database --query "Quercus ilex" --limit 10
```

**macOS / Linux (Bash):**

```bash
DATA_DIR="$HOME/.local/share/leafy-open-knowledge"
CACHE_DIR="$DATA_DIR/raw/wfo-2026-06"
DATABASE="$DATA_DIR/build/wfo-2026-06.sqlite3"

leafy-ok wfo fetch --cache-dir "$CACHE_DIR"
leafy-ok wfo build --archive "$CACHE_DIR/wfo_plantlist_2026-06.zip" --output "$DATABASE"
leafy-ok wfo stats --database "$DATABASE"
leafy-ok wfo search --database "$DATABASE" --query "Quercus ilex" --limit 10
```

The search result distinguishes accepted name usages from synonyms and preserves the WFO taxon identifier. Continue with `leafy-ok wfo taxon --id <WFO_ID>`, `leafy-ok wfo synonyms --taxon-id <WFO_ID>` or `leafy-ok wfo path --taxon-id <WFO_ID>`. Use the same database for all commands. See [the full WFO guide](docs/wfo-backbone.md) for source integrity, record counts and limitations.

**Use it from Python:**

```python
from leafy_open_knowledge.taxonomy_db import TaxonomyDatabase

database_path = "path/to/wfo-2026-06.sqlite3"

with TaxonomyDatabase(database_path) as plants:
    for match in plants.search_names("Quercus ilex", limit=10):
        print(match["scientific_name"], match["relation_status"], match["taxon_id"])

    taxon = plants.get_taxon("wfo-0000291202")
    if taxon is not None:
        print(taxon["scientific_name"], taxon["rank"])
        print(plants.get_synonyms(taxon["taxon_id"], limit=20))
        print(plants.get_taxonomy_path(taxon["taxon_id"]))
```

The explorer opens both databases in read-only mode. Scientific names use prefix search; common names use a separate source-aware SQLite index that can combine Wikidata and VASCAN records. It preserves provider, dataset release, licence, source-scoped taxon IDs, preferred-name flags, evidence classes and review status. Language and source filters are available; no cross-provider taxonomic merge is implied.

### Browse plants without writing code

Build a source-aware common-name index from the two published source releases, then start the explorer:

```powershell
$Data = Join-Path $HOME "Leafy-Open-Knowledge-Data"
$Combined = Join-Path $Data "exports\vernacular-multisource-v1.jsonl.gz"
$Index = Join-Path $Data "build\vernacular-multisource-v1.sqlite3"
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
leafy-ok wfo explore --database (Join-Path $Data "build\wfo-2026-06.sqlite3") --vernacular-database $Index
```

Then open http://127.0.0.1:8765. Search common names, filter by exact BCP 47 language tag or source provider, and inspect each record's source citation, licence, source-scoped taxon ID, preferred-name status and review state. WFO scientific-name search remains separate. The explorer runs locally, opens both databases read-only, binds to loopback and needs no JavaScript build tools or external service. See [the plant explorer guide](docs/plant-explorer.md).

Wikidata records remain `community_contributed` and pending review; VASCAN records remain `source_attested` and pending review. Neither class is promoted to expert-verified status automatically. To reproduce the VASCAN release from its raw archive instead of using the published artifact, see [the multilingual data guide](docs/multilingual-names.md).

## WFO taxonomic backbone

The pinned World Flora Online Plant List 2026-06 package contains distinct source records:

| Record type | Rows |
|---|---:|
| Scientific-name records | 1,663,770 |
| Taxon concepts | 454,688 |
| Synonym usages | 1,026,322 |
| Unlinked name usages in this snapshot | 182,760 |
| Bibliographic references | 2,549,185 |
| Type-material records | 353,745 |

These are **not counts of unique accepted species**. They include different record classes and taxonomic ranks. The source archive is CC0 1.0 according to its [Zenodo record](https://doi.org/10.5281/zenodo.20782718). The importer builds an indexed SQLite database locally; large source archives and generated databases are not committed to Git.

See [the WFO backbone guide](docs/wfo-backbone.md) for reproduction instructions, source details and integrity warnings.

## Multilingual names

The project defines a provenance-aware schema for common, folk, regional, Indigenous, trade and historical names. The Wikidata importer links P1843 taxon common-name statements to WFO identifiers (P7715), preserves original language tags, non-Latin scripts, statement IDs and available references, and keeps imported claims pending independent review. The VASCAN adapter preserves its own taxon IDs, English/French names, preferred-name flags, source citations and CC0 release metadata; it never treats those IDs as WFO identifiers. It defaults to the new WDQS v2 endpoint; the legacy v1 endpoint is available only through the explicit `LEAFY_WDQS_ENDPOINT=v1` transition setting. WFO synonym identifiers remain linked to their accepted WFO target rather than being silently normalized; WFO name usages without a current accepted/synonym relationship remain explicitly unresolved.

A live WDQS v2 throughput pilot queried 500 accepted WFO name identifiers and retrieved 715 assertions across 98 taxa, 87 distinct BCP 47 tags (79 primary language subtags), and 650 assertions with at least one source reference; the JSONL passed validation. The pinned sample is available at [the pilot JSONL](data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl), with its [machine-readable coverage report](data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.coverage.json). Reproduce the report with `leafy-ok coverage-vernacular`. This deterministic pilot is not a full harvest or a globally representative sample. Independent language review and broad source coverage have not yet been completed. Wikidata labels and aliases are kept separate from attested vernacular-name claims. Additional GBIF vernacular names will only be imported from individually reviewed checklist datasets with compatible licences. VASCAN is the first admitted GBIF checklist source. Machine translations are never treated as attested plant names.

See [the multilingual names policy](docs/multilingual-names.md), including the taxonomy-aware coverage atlas and its reproducible CLI workflow.

## Repository layout

- `schemas/v1/`: versioned JSON Schemas.
- `data/taxa/`: small, pinned, attributed reference snapshots.
- `data/vernacular/`: a pinned CC0 multilingual pilot and reproducible coverage report.
- `data/sources/`: machine-readable source manifests and licence evidence.
- `data/releases/`: immutable, versioned data releases.
- `examples/`: fictional illustrative records.
- `src/leafy_open_knowledge/`: Python validation, import, query/index helpers and the packaged local web explorer.
- `scripts/`: reproducible source snapshot refresh tools.
- `docs/`: data principles, source policies and reproducibility guides.
- `tests/`: automated tests.

## Design principles

1. **Observation before explanation.** Store what was seen before assigning a cause.
2. **Traceability.** Preserve source, method, timestamp and transformation history.
3. **Taxonomy is source-scoped.** Preserve competing taxonomic concepts; do not silently choose one.
4. **Language is evidence.** Never invent vernacular names or silently machine-translate them.
5. **Uncertainty is data.** Missing, ambiguous or disputed information remains explicit.
6. **No forced conclusion.** Abstention is valid when evidence is insufficient.
7. **Respect for rights and communities.** Verify licences and follow consent and community protocols, especially for Indigenous knowledge.

## Scope and limitations

This repository is independent of the proprietary Leafy application and its diagnostic engine. It does not guarantee plant identification or diagnosis, replace expert assessment, or treat a model score as calibrated certainty. It does not yet contain a complete multilingual vernacular-name corpus.

No private Leafy source code, models, weights, datasets, prompts, credentials, services or user data belong here.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [GOVERNANCE.md](GOVERNANCE.md), [the roadmap](docs/roadmap.md), [the plant explorer guide](docs/plant-explorer.md), [the data principles](docs/data-principles.md), [the taxon corpus guide](docs/taxon-reference-corpus.md), [the multilingual names policy](docs/multilingual-names.md) and [SECURITY.md](SECURITY.md).

## Licensing

Code is MIT licensed. Original documentation and examples are CC BY 4.0 unless stated otherwise. Third-party datasets retain their own licences and attribution requirements; see [DATA-SOURCES.md](DATA-SOURCES.md).
