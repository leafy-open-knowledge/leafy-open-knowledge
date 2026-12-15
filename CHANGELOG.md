# Changelog

Notable project changes are recorded here.

## 0.10.0 — 2026-12-14

- Added a checksum-pinned VASCAN v37.17 Darwin Core Archive importer with embedded EML/CC0 validation, deterministic source IDs, exact-duplicate accounting and source-native synonym preservation.
- Added `source_attested` evidence and source-level dataset scope and preferred-name metadata without promoting records to expert-verified status.
- Upgraded the vernacular SQLite index to schema v2 with multi-provider source summaries, evidence/review counts, source filtering and source-scoped taxon references; retained read compatibility with v1 indexes.
- Updated the local explorer to show provider-specific provenance, licence, release, preferred-name state and source-aware evidence labels.
- Added VASCAN source manifests, reproducibility documentation and regression tests for multi-source search and import safety.
- Made vernacular validation and coverage reporting stream both plain JSONL and gzip-compressed JSONL without manual decompression.

## 0.9.0 — 2026-12-14

- Added a schema-validated, atomic SQLite index builder for JSONL and gzip JSONL vernacular assertions; source evidence, language tags, WFO synonym mappings and pending-review status remain intact.
- Added common-name prefix search and exact BCP 47 language filtering to the local plant explorer, with visible Wikidata provenance and pending-review notices.
- Added a read-only vernacular database interface, index statistics and loopback-only explorer integration.
- Updated the WDQS User-Agent to use the package's actual version.

## 0.8.0 — 2026-12-14

- Added a dependency-free local browser explorer for the pinned WFO SQLite database, with scientific-name prefix search, accepted/synonym/unlinked distinctions, taxonomic paths and source-listed synonyms.
- Added a read-only loopback-only HTTP interface with bounded inputs, parameterized database queries, restrictive browser security headers and no cross-origin access.
- Packaged the explorer's HTML, CSS and JavaScript assets in Python distributions and documented Windows/macOS/Linux startup.
- Added HTTP integration tests for search, taxon details, source metadata, static assets, invalid inputs and remote-bind rejection.

## 0.7.0 — 2026-12-14

- Added a reproducible taxonomy-aware vernacular coverage atlas grouped by WFO family, taxonomic rank and language.
- Separated unique WFO name usages from assertion rows so repeated claims cannot inflate coverage percentages.
- Derived the exact queried prefix from a matching v2 harvest state or completed import report; verified output identity, release, batch progress, durable byte count and assertion count before analysis.
- Added a dedicated JSON Schema, CLI validation command and regression tests for WFO hierarchy cycles, synonym mapping, unlinked usages and stale manifests.
- Compiled the vernacular JSONL schema validator once per file instead of reloading and recompiling it for every assertion, preserving streaming validation while reducing large-harvest overhead.
- Switched package license metadata to the SPDX `MIT` expression and explicit license files, removing the deprecated setuptools license-table configuration.
- Added explicit BCP 47 region-subtag coverage without inferring geographic usage or misclassifying extension/private-use subtags.

## 0.6.3 — 2026-12-13

- Record a distinct UTC retrieval timestamp for every WDQS batch, including resumed imports.
- Version resumable harvest state to v2 and preserve the harvest start, first-batch and last-batch timestamps.
- Added a deterministic resume test proving records from separate batches retain separate retrieval timestamps.

## 0.6.2 — 2026-12-13

- Changed Wikidata assertion identity to the pair of source statement ID and WFO name-usage ID, preserving legitimate one-to-many P7715 crosswalks.
- JSONL validation now rejects duplicate statement-to-WFO mappings while allowing one source statement to map to multiple WFO identifiers.
- Coverage reports expose the number of multi-mapped source statements.
- Added parser and validator regression tests for accepted-name/synonym crosswalks.

## 0.6.1 — 2026-12-13

- Changed coverage-report generation to stream JSONL records instead of materializing the full dataset in memory.
- Kept coverage output byte-for-byte deterministic for the pinned pilot; the 10,000-ID partial harvest report also regenerates identically.

## 0.6.0 — 2026-12-13

- Added a versioned, CC0 Wikidata P1843 pilot snapshot covering 500 accepted WFO identifiers.
- Added a deterministic multilingual coverage atlas CLI with BCP 47 tag, primary-language, explicit-script, taxon, evidence, reference, review-state and non-ASCII metrics.
- Added a JSON Schema for coverage reports, atomic report writing, report validation and cross-platform CI reproduction checks.
- Vernacular JSONL validation now rejects duplicate Wikidata statement identifiers as well as duplicate assertion identifiers.
- Added tests proving the committed pilot coverage report can be regenerated exactly from its JSONL source.

## 0.5.0 — 2026-12-13

- Migrated the default Wikidata Query Service endpoint to the new WDQS v2 API.
- Added an explicit, allowlisted v1 transition override through `LEAFY_WDQS_ENDPOINT`.
- Split name/statement retrieval from reference retrieval to avoid expensive optional-reference joins on WDQS v2; added server-side query deadlines and fail-fast handling for HTTP 504.
- Preserved both legacy 16-hex and UUID-form Wikidata statement GUIDs.
- Added endpoint, query-splitting, rate-limit and GUID tests; completed a live 500-ID throughput pilot with 715 assertions across 98 taxa and 87 distinct BCP 47 tags (79 primary language subtags), 650 assertions with at least one source reference, and a passing JSONL validation.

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
