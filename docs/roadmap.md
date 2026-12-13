# Project roadmap

This roadmap prioritizes trust, reproducibility and real reuse over raw row counts.

## Phase 1 — Reproducible plant backbone (in progress)

- [x] Pin a source release with DOI, declared licence and archive checksum.
- [x] Preserve source-native taxon, name, synonym, reference and type-material records.
- [x] Build an indexed local SQLite database with source metadata.
- [x] Report orphaned and unresolved source relationships without inventing repairs.
- [x] Add CLI search and taxonomic path queries.
- [ ] Publish a signed release with wheel, checksums and machine-readable build report.
- [ ] Add independent botanical review of a stratified sample of imported records.

## Phase 2 — Multilingual vernacular names

- [x] Publish a language-aware assertion schema and source policy.
- [x] Implement a reproducible Wikidata P1843 importer linked by WFO P7715 identifiers, preserving language tags, statement IDs, references and WFO synonym-to-accepted mappings.
- [ ] Complete a rate-limit-compliant full Wikidata harvest and publish its source snapshot and coverage report.
- [ ] Add a separate discovery-only layer for Wikidata labels and aliases; never count them as attested vernacular names by default.
- [ ] Implement GBIF ChecklistBank ingestion only for individually reviewed source datasets and licences.
- [ ] Add national/regional floras with compatible licences and explicit source metadata.
- [ ] Build a language and script coverage report, including missingness and source bias.
- [ ] Establish expert review and community contribution workflows.
- [ ] Publish a first audited multilingual release; do not count generated translations as attested names.

## Phase 3 — Interoperability and quality

- [ ] Map to Darwin Core and taxonomic exchange formats without losing source-specific concepts.
- [ ] Add stable crosswalks among WFO, Catalogue of Life, GBIF and national authorities.
- [ ] Add conflict detection for homonyms, competing accepted concepts and changed identifiers.
- [ ] Add provenance-aware diff reports between source releases.
- [ ] Add deterministic exports for JSONL, CSV and Parquet.
- [ ] Publish benchmarks for search recall, false matches and unresolved-name handling.

## Phase 4 — Community and ecosystem

- [ ] Recruit botanical institutions, taxonomists, language experts and maintainers.
- [ ] Publish contribution guidelines and source-review decisions.
- [ ] Triage issues and review external pull requests on a visible cadence.
- [ ] Track real package downloads, downstream dependents, citations and integrations.
- [ ] Release changelogs and migration notes with every version.
- [ ] Document governance and maintainership succession.

## Success measures

Report these separately; never collapse them into one vanity number:

- Source records by entity type and release.
- Accepted concepts by taxonomic rank.
- Vernacular assertions by language, script, region, source and evidence class.
- Proportion of assertions with traceable provenance and compatible licence.
- Ambiguous mappings and unresolved records.
- Independent expert-reviewed sample accuracy.
- External contributors, merged pull requests, releases and downstream integrations.
- Package downloads and citations, with caveats about automated traffic.

A record count is not evidence of correctness or adoption. The project succeeds when external users can reproduce, audit and rely on its data for a clearly defined task.
