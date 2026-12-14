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

**Early-stage open data tooling and specification.** The observation and taxon schemas are versioned, and the WFO 2026-06 SQLite backbone is reproducible and queryable. A full Wikidata P1843 harvest has now traversed all 1,663,770 WFO name-usage identifiers, yielding 278,174 community-contributed assertions across 354 BCP 47 tags (including script and region variants); 100,613 WFO name usages have at least one assertion. The full harvest is packaged as a versioned CC0 data release in `data/releases/wikidata-p1843-wfo-2026-06-full-v1/`; all assertions remain community-contributed and pending independent review. Independent expert review, broader licensed-source ingestion and representative global language coverage remain incomplete. This is not yet a comprehensive or expert-validated multilingual plant-name dataset.

## Quick start

Python 3.10 or newer.

    python -m pip install -e ".[dev]"
    pytest
    leafy-ok validate examples/observation.example.json
    leafy-ok validate-taxa data/taxa/catalogue-of-life-2026-11-20-xr.json
    leafy-ok validate-vernacular data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl
    leafy-ok coverage-vernacular data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl --output coverage-report.json
    leafy-ok validate-coverage coverage-report.json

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

The explorer opens both databases in read-only mode. Scientific names use prefix search; common names use a separate SQLite index built from the published Wikidata P1843 corpus. Common-name assertions remain community-contributed and pending review; this is not a fuzzy spelling resolver.

### Browse plants without writing code

Build the common-name index from the published compressed corpus, then start the explorer:

```powershell
leafy-ok vernacular-index build --input data/releases/wikidata-p1843-wfo-2026-06-full-v1/wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.gz --output "$HOME\Leafy-Open-Knowledge-Data\build\wikidata-p1843-wfo-2026-06.sqlite3"

leafy-ok wfo explore --database "$HOME\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3" --vernacular-database "$HOME\Leafy-Open-Knowledge-Data\build\wikidata-p1843-wfo-2026-06.sqlite3"
```

Then open http://127.0.0.1:8765. The explorer offers scientific-name search, common-name prefix search, exact BCP 47 language filters, taxonomic paths and source evidence. It runs locally, opens both databases read-only, binds to loopback and needs no JavaScript build tools or external service. See [the plant explorer guide](docs/plant-explorer.md).

Common-name results are visibly marked as community-contributed and pending independent review; a source reference is not presented as expert verification.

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

The project defines a provenance-aware schema for common, folk, regional, Indigenous, trade and historical names. The Wikidata importer links P1843 taxon common-name statements to WFO identifiers (P7715), preserves original language tags, non-Latin scripts, statement IDs and available references, and keeps imported claims pending independent review. It defaults to the new WDQS v2 endpoint; the legacy v1 endpoint is available only through the explicit `LEAFY_WDQS_ENDPOINT=v1` transition setting. WFO synonym identifiers remain linked to their accepted WFO target rather than being silently normalized; WFO name usages without a current accepted/synonym relationship remain explicitly unresolved.

A live WDQS v2 throughput pilot queried 500 accepted WFO name identifiers and retrieved 715 assertions across 98 taxa, 87 distinct BCP 47 tags (79 primary language subtags), and 650 assertions with at least one source reference; the JSONL passed validation. The pinned sample is available at [the pilot JSONL](data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl), with its [machine-readable coverage report](data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.coverage.json). Reproduce the report with `leafy-ok coverage-vernacular`. This deterministic pilot is not a full harvest or a globally representative sample. Independent language review and broad source coverage have not yet been completed. Wikidata labels and aliases are kept separate from attested vernacular-name claims. GBIF vernacular names will only be imported from individually reviewed checklist datasets with compatible licences. Machine translations are never treated as attested plant names.

See [the multilingual names policy](docs/multilingual-names.md), including the taxonomy-aware coverage atlas and its reproducible CLI workflow.

## Repository layout

- `schemas/v1/`: versioned JSON Schemas.
- `data/taxa/`: small, pinned, attributed reference snapshots.
- `data/vernacular/`: a pinned CC0 multilingual pilot and reproducible coverage report.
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
