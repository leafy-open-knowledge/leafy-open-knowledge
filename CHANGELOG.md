# Changelog

Notable project changes are recorded here.

## 0.4.0 — 2026-12-13

- Added a reproducible Wikidata P1843 vernacular-name importer linked through WFO P7715 identifiers.
- Preserved non-Latin text, language tags, statement IDs, references, accepted/synonym mappings and unresolved WFO name usages.
- Extended the vernacular-name schema with source statement references and synonym-to-accepted taxon links.
- Added resumable, checkpointed JSONL harvesting and CLI commands for importing and validating multilingual assertions.
- Kept Wikidata assertions pending independent review; no bulk harvest or expert verification is claimed yet.

## 0.3.0 — 2026-12-13

- Added a reproducible importer for the pinned World Flora Online Plant List 2026-06 ColDP release.
- Added source-preserving SQLite tables, indexes, read-only query helpers and integrity reports.
- Added WFO CLI commands for fetch, build, stats, search, taxon, synonyms and taxonomy paths.
- Added a language-aware vernacular-name schema and multilingual source-quality policy.
- Documented source licences, release identity, local build counts and integrity warnings.
- Kept large source archives and generated databases outside Git.

## 0.2.0 — 2026-12-13

- Added a pinned five-species Catalogue of Life taxon reference snapshot.
- Added a dedicated taxon-corpus JSON Schema and provenance invariants.
- Added `leafy-ok validate-taxa` and a standard-library refresh script.
- Documented source attribution, licensing, release pinning, and limitations.

## 0.1.0 — 2026-12-13

- Initial public release of the observation record schema (v1.0.0).
- Added provenance, context, evidence, interpretation, and uncertainty fields.
- Added a Python JSON Schema validator and command-line interface.
- Added fictional examples, documentation, tests, and GitHub Actions CI.
