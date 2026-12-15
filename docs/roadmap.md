# Project roadmap

This roadmap prioritizes trust, reproducibility and real reuse over raw row counts.

## Phase 1 — Reproducible plant backbone (in progress)

- [x] Pin a source release with DOI, declared licence and archive checksum.
- [x] Preserve source-native taxon, name, synonym, reference and type-material records.
- [x] Build an indexed local SQLite database with source metadata.
- [x] Report orphaned and unresolved source relationships without inventing repairs.
- [x] Add CLI search and taxonomic path queries.
- [x] Deliver a first no-code local web explorer for scientific-name search, taxonomic paths and source-listed synonyms.
- [x] Extend the explorer with source-aware common-name search, exact BCP 47 language/source filters and source-level evidence views; imported records remain visibly pending review.
- [ ] Publish a signed release with wheel, checksums and machine-readable build report.
- [ ] Add independent botanical review of a stratified sample of imported records.

## Phase 2 — Multilingual vernacular names

- [x] Publish a language-aware assertion schema and source policy.
- [x] Implement a reproducible Wikidata P1843 importer linked by WFO P7715 identifiers, preserving language tags, statement IDs, references and WFO synonym-to-accepted mappings.
- [x] Complete a rate-limit-compliant Wikidata P1843 harvest across all 1,663,770 WFO 2026-06 name-usage identifiers; validate the JSONL and coverage reports locally.
- [x] Publish the compressed immutable source snapshot, completion manifest, schema and validated coverage reports as a versioned data release.
- [x] Add a distinct `source_attested` evidence class for traceable institutional source records that have not yet passed Leafy's independent review.
- [x] Implement and pin the VASCAN v37.17 CC0 checklist adapter, preserving its own taxon IDs, English/French names, preferred-name flags, source citations and native synonym targets.
- [x] Upgrade the vernacular index and explorer to support multiple source providers without collapsing their taxon identifiers or evidence classes.
- [ ] Add a separate discovery-only layer for Wikidata labels and aliases; never count them as attested vernacular names by default.
- [x] Admit VASCAN v37.17 from GBIF ChecklistBank after verifying its individual CC0 licence and pinning the archive checksum.
- [ ] Add further GBIF ChecklistBank datasets only after individually reviewing their licences and provenance.
- [ ] Add more national/regional floras with compatible licences and explicit source metadata.
- [x] Generate and validate language/script and taxonomy-aware coverage reports for the full pinned WFO identifier scope; expose source bias and missingness without inferring absent data.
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

## Research directions — proposals and pilots

These ideas are intentionally separated from delivered capabilities. Each should begin with a small experiment and a public acceptance criterion.

### 1. Source-scoped botanical knowledge graph

Represent each provider's taxon concept and name usage as its own node. Add explicit, typed edges for exact identifier matches, accepted-name relations, synonymy, parent-child classification, replacement identifiers and unresolved candidate links. Never merge two provider concepts just because their scientific-name strings match.

**Pilot:** compare 100 stratified plant names across WFO, Catalogue of Life and one regional checklist. Measure exact matches, one-to-many mappings, conflicts and unresolved cases against a manually reviewed sample.

**Current experiments (2026-12-15):** two reproducible candidate-discovery samples are published: (1) 100 WFO 2026-06 species queried against COL26 Base; (2) 100 accepted VASCAN species across 10 regional families compared with WFO 2026-06 and COL26 Base. They preserve source-native IDs, accepted/synonym status, rank, authorship strings and family evidence; zero crosswalks are accepted automatically. No independent botanical adjudication has yet been performed. This remains a partial pilot, not completion of the acceptance criteria above.

### 2. Taxonomy Diff Observatory

For each new source release, produce a reproducible change ledger: added/deleted identifiers, changed status, rank, parent, synonym target, authorship and spelling. Separate source edits from Leafy's interpretation, and generate a review queue for potentially consequential changes.

**Pilot:** diff two consecutive WFO releases and manually verify a sample of each change class. Acceptance requires deterministic output and zero silent identifier reassignment.

### 3. Language Coverage Atlas

**Initial pilot delivered in v0.6.0:** the `coverage-vernacular` CLI produces a deterministic JSON report with BCP 47 tag counts, primary-language subtags, explicit script subtags, taxon counts, evidence classes, review states, reference coverage and integrity metrics. It deliberately does not infer a script from the language or text, and it labels non-ASCII counts as a character metric rather than script classification.

Next, publish a matrix of language × script × taxonomic family × source × evidence class. Show both raw counts and coverage denominators where a source supplies them. Expose geographic or source gaps as missing evidence, never as proof that a language has no plant names.

**Next pilot:** stratify P1843 coverage across at least three diverse plant families and multiple source backbones, then publish an explicit missingness/bias report.

### 4. Open Name Resolution Benchmark

Create a public, expert-reviewed evaluation set containing positive matches and difficult negatives: homonyms, near-spellings, historical synonyms, cultivar names, trade names, OCR noise, transliterations and names shared across taxa. Evaluate precision, recall, calibration and abstention separately by language and script.

**Pilot:** start with 500 adjudicated examples across at least five scripts. Keep the hidden test split out of the training/tuning loop; publish the annotation guide and disagreement rate.

### 5. Proof-carrying data releases

Every generated release should ship with a machine-readable build manifest: exact source versions and DOI/URLs, licence decisions, checksums, transformation version, counts, validation results, exclusions and known limitations. A user should be able to reproduce the same release from the manifest without trusting an undocumented manual process.

**Pilot:** generate a manifest for one WFO + Wikidata snapshot and verify it from a clean environment before adding signatures or attestations.

### 6. Community review without popularity contests

Build a review queue where a proposed correction includes the source evidence, taxon concept, language/region scope and conflict history. Reviewer expertise and conflicts of interest should be visible; consensus should not be decided by raw votes. Provide an appeal and correction/takedown path, especially for Indigenous and community-held knowledge.

**Pilot:** publish a review protocol and test it on a small, low-sensitivity set with volunteer botanists and language specialists before accepting community submissions at scale.

### 7. A stable adapter contract for new data providers

Define a small provider-adapter interface and source manifest so every new checklist is ingested with the same minimum guarantees: provider identity, dataset key, release, licence evidence, record identifier, retrieval time, raw payload lineage and validation report. Provider-specific fields remain available rather than being discarded by a lowest-common-denominator schema.

**Pilot:** implement a second adapter only after a dataset's licence and provenance have been reviewed; test that the same record can be reproduced from its source manifest.

### Proposed order

1. Keep the published full-scope Wikidata release reproducible and monitor its source/API assumptions.
2. Publish the VASCAN vernacular JSONL as a separate immutable CC0 data release with checksums and a build report.
3. Validate the combined WFO + Wikidata + VASCAN explorer end-to-end on real records and document source filters, evidence labels and source-specific IDs.
4. Add another regional checklist only after individual licence/provenance review; compare source coverage and bias rather than merely adding volume.
5. Extend the WFO-COL candidate pilot with VASCAN only for its regional scope, then manually adjudicate matches, conflicts and unresolved cases before accepting any crosswalk.
6. Establish expert/community review and a public correction workflow before promoting any names to `attested` or `expert_verified`.
7. Publish an independently reviewed name-resolution benchmark and track real downstream integrations.

These directions are research proposals, not claims about existing functionality or promised results.
