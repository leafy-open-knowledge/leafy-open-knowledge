# Multilingual botanical names

## Objective

Build a global, multilingual layer of documented vernacular plant-name assertions linked to source-scoped taxon identifiers. Preserve regional usage, original scripts and competing evidence rather than flattening names into one universal answer.

The goal is broad language coverage, including languages whose names are written in non-Latin scripts. Coverage is measured from imported source records; it is never inferred from the number of languages supported by Unicode or BCP 47.

## Evidence classes

- `source_attested`: explicitly published in a traceable source dataset, with source identity and licence preserved, but not yet independently reviewed by Leafy.
- `attested`: explicitly present in a traceable source and independently reviewed under this project's review policy.
- `expert_verified`: reviewed by an accountable botanical or language expert, with review evidence.
- `community_contributed`: a community-maintained claim that has not yet passed this project's independent review.
- `machine_transliterated`: deterministic derived form, stored separately from the source spelling.
- `machine_translated`: discovery hint only, never an attested vernacular name.

Wikidata imports are classified as `community_contributed` and `pending`, even when the Wikidata statement has a reference. A reference is retained as evidence for later review; it does not mean Leafy has independently verified the name.

VASCAN imports are classified as `source_attested` and `pending`: the name is present in an institutional checklist with source-level provenance, but Leafy has not independently reviewed each assertion. This category is distinct from community-maintained claims and from Leafy-reviewed `attested` records.

Only `attested` and `expert_verified` records are eligible for default display as established vernacular names.

## Wikidata ingestion

Wikidata structured data is CC0. The importer uses two explicit properties:

- P7715 — World Flora Online identifier.
- P1843 — taxon common name, a monolingual text value whose language tag is preserved.

The exact WFO identifier is used to link the Wikidata item to the pinned WFO 2026-06 name usage. Accepted names, WFO synonym usages and WFO name usages without an accepted/synonym relationship in the pinned snapshot are retained. For a synonym, the record preserves the original WFO identifier, source name, relation status and accepted WFO target; it does not silently rewrite the synonym as the accepted name. Unlinked names remain explicitly unresolved and are never assigned an invented accepted target.

In the pinned WFO 2026-06 database, the 1,663,770 name usages comprise 454,688 accepted usages, 1,026,322 synonym usages and 182,760 usages without an accepted/synonym relationship in this snapshot. These are source-record counts, not unique species counts. “Unlinked” describes the relationship state in this release; it does not by itself prove that a name is invalid.

The importer preserves:
- Wikidata item ID and statement GUID.
- Exact P1843 text and its original language tag.
- Wikidata statement rank (deprecated statements are excluded from the default import).
- Every reference node returned for the statement, including `stated in`, reference URL and retrieval date when present.
- WFO source identifier, source spelling, relation status and accepted target for synonyms.
- Retrieval timestamp, CC0 licence and source attribution.

No language, script, geographic region or community context is guessed when the source does not provide it. Unicode text is retained verbatim; transliterations and translations are separate future assertions, never replacements.

The WDQS v2 importer uses two sequential queries per batch: first it retrieves P1843 statements and their ranks; then it retrieves reference nodes only for the statement URIs returned by the first query. This avoids a broad optional-reference join that timed out in the v2 backend. Reference requests are spaced by at least 0.5 seconds, each request carries an explicit server-side deadline, and a 504 is surfaced rather than blindly retrying the same expensive query. Each batch records its own UTC retrieval timestamp; resumed runs preserve the original harvest start and the first/last batch timestamps.

A single Wikidata P1843 statement can be linked to multiple WFO identifiers through P7715, for example an accepted name and a synonym that points to the same accepted taxon. The assertion identifier therefore identifies a `(Wikidata statement, WFO name-usage identifier)` mapping, not just the Wikidata statement. Repeated source statement IDs are valid when the WFO identifier differs; duplicate mappings for the same statement and WFO identifier are rejected. The coverage atlas reports how many source statements have multiple WFO mappings.

A live WDQS v2 throughput pilot on 2026-12-13 queried 500 accepted WFO 2026-06 name identifiers: 20 selected known species plus 480 additional accepted WFO taxa. It retrieved 715 assertions across 98 of the 500 queried taxa. The export contains 87 distinct BCP 47 tags representing 79 primary language subtags (regional and script variants are counted separately); 650 assertions have at least one source reference, represented by 879 reference rows and 168 unique reference nodes. A total of 425 name strings contain non-ASCII characters; the sample includes Han, Cyrillic, Arabic, Hebrew, Devanagari, Gurmukhi, Bengali, Tamil, Sinhala, Malayalam, Georgian and Thai text. All 715 records remain pending review, passed the JSONL validator, and have unique assertion identifiers and unique statement-to-WFO mappings. This is a deterministic throughput pilot, not a random or globally representative sample, a complete harvest or a global coverage claim.

### Full WFO 2026-06 identifier harvest

A rate-limit-compliant WDQS v2 harvest completed on 2026-12-14. It traversed all **1,663,770** WFO 2026-06 name-usage identifiers in 3,328 sequential batches and retrieved **278,174** P1843 assertion-to-WFO mappings.

Validated local coverage reports record:

- 100,613 distinct WFO name usages with at least one assertion.
- 354 distinct BCP 47 tags, including script and region variants, representing 304 primary language subtags.
- 266,231 assertions with at least one source reference, represented by 355,799 reference rows and 47,268 unique reference nodes.
- 194,292 name assertions containing non-ASCII characters.
- Zero duplicate assertion identifiers and 449 source statements mapped to multiple WFO name usages.
- 738 WFO families in scope, 687 with at least one assertion; 29 taxonomic ranks and 11,630 language-by-family pairs.
- 6.0473% of all WFO name usages have an assertion; coverage is 6.6757% within the family-mapped scope.

The largest tag counts include `zh` (81,555), `zh-hans` (73,359) and `en` (46,808). These counts demonstrate substantial source imbalance; tag variants are not counts of distinct language communities. The harvest covers the complete WFO identifier universe, but Wikidata's community-maintained claims remain incomplete, source-biased and unverified by this project. Every imported assertion remains `community_contributed` and `pending`. A missing claim is not evidence that a language or community lacks a plant name.

The compressed full-harvest JSONL, completion manifest, immutable snapshot metadata, schema and both validated coverage reports are packaged in [`data/releases/wikidata-p1843-wfo-2026-06-full-v1/`](../data/releases/wikidata-p1843-wfo-2026-06-full-v1/). The release manifest and `SHA256SUMS.txt` provide file-level integrity checks. The uncompressed source JSONL and WFO SQLite database remain outside Git; the committed gzip archive is the public data artifact. Every assertion remains community-contributed and pending independent review.

### VASCAN regional checklist import

The VASCAN v37.17 Darwin Core Archive is pinned by dataset key, DOI, release date, licence evidence and SHA-256 in [`data/sources/vascan-2026-08-04.json`](../data/sources/vascan-2026-08-04.json). It contributes 32,976 unique English/French vernacular assertions across 9,197 source taxon identifiers after one exact duplicate extension row is counted and skipped. The archive is CC0 1.0; it is regional and is not a replacement for WFO.

Reproduce the source-preserving JSONL export after downloading the exact archive to a data directory outside the repository:

```powershell
leafy-ok vascan import-vernacular `
  --archive E:\Leafy-Open-Knowledge-Data\sources\vascan\2026-08-04\dwca-vascan-v37.17.zip `
  --manifest data\sources\vascan-2026-08-04.json `
  --output E:\Leafy-Open-Knowledge-Data\exports\vascan-2026-08-04-vernacular-v1.jsonl
```

The importer verifies the archive checksum, embedded EML title/date/CC0 declaration, Darwin Core layout, core links, source counts and every output assertion against the schema. It refuses to overwrite an existing output. VASCAN numeric identifiers remain VASCAN identifiers; native synonym targets are preserved in that same source release and are not represented as WFO crosswalks. The source's dataset-level geographic scope is not copied into per-name usage locations. Every imported assertion remains `source_attested` and `pending` Leafy review.

The local explorer's source-aware index can combine this JSONL with the Wikidata corpus while preserving source provider, dataset, release, licence, preferred-name flag, evidence class, review status and source-scoped taxon IDs. A source filter keeps providers separate; no cross-provider taxonomic merge is implied.

### Reproduce an import

Build the WFO database first, then run a bounded smoke import before a full harvest:

```powershell
leafy-ok wikidata vernacular `
  --database E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3 `
  --output E:\Leafy-Open-Knowledge-Data\exports\wikidata-p1843-wfo-2026-06.jsonl `
  --batch-size 500 --delay-seconds 2 --max-batches 1

# Continue from the last durable batch checkpoint
leafy-ok wikidata vernacular `
  --database E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3 `
  --output E:\Leafy-Open-Knowledge-Data\exports\wikidata-p1843-wfo-2026-06.jsonl `
  --batch-size 500 --delay-seconds 2 --resume
```

The bounded run returns `status: partial` and leaves a `.partial` JSONL plus a `.state.json` checkpoint. Continue with the same database, output path and batch size using `--resume`; the final JSONL and companion `.report.json` are published only after every batch completes. If a batch fails, rerun with `--resume` after connectivity recovers. Existing outputs are never overwritten unless `--overwrite` is explicitly supplied; `--resume` and `--overwrite` cannot be combined.

Validate the JSONL export:

```powershell
leafy-ok validate-vernacular E:\Leafy-Open-Knowledge-Data\exports\wikidata-p1843-wfo-2026-06.jsonl
```

### Reproduce the language coverage atlas

The repository includes a pinned 500-ID pilot at `data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl` and its deterministic report at `data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.coverage.json`.

Generate and validate a report for any validated vernacular JSONL snapshot:

```powershell
leafy-ok coverage-vernacular data/vernacular/wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl --output coverage-report.json
leafy-ok validate-coverage coverage-report.json
```

The report streams the JSONL input and exposes BCP 47 tag counts, primary language subtags, explicit script and region subtags, taxon counts, evidence classes, review states, reference coverage, duplicate identifiers and non-ASCII name counts. It deliberately does not infer a script from the language or from the text. Region subtags are counted only in their BCP 47 grammar position; they are language-tag metadata, not evidence of geographic usage scope. Extension and private-use subtags are not mistaken for scripts or regions. Regional/script tag variants are counted separately, and non-ASCII is not treated as a non-Latin script classifier. These metrics describe the supplied snapshot only; they do not measure global completeness or language vitality.

### Taxonomy-aware coverage atlas

The language-only report cannot show whether source assertions cover plant families and taxonomic ranks evenly. `coverage-taxonomy` joins a validated Wikidata JSONL harvest to the pinned WFO hierarchy and reports the number of queried WFO name usages and asserted name usages by family and rank, plus a sparse language-by-family matrix. It counts unique WFO name usages separately from assertion rows so multiple vernacular claims for one usage cannot inflate the coverage percentage. The output also preserves the harvest manifest type, batch size when known, completed-batch count and original UTC start/first/last retrieval timestamps.

For a resumable v2 harvest, pass the matching `.partial` JSONL and `.state.json` files. The command verifies the output name, release, completed batch count, byte checkpoint and assertion count before using the exact lexicographic prefix queried by the importer:

```powershell
leafy-ok coverage-taxonomy `
  --database E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3 `
  --vernacular E:\Leafy-Open-Knowledge-Data\exports\wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.partial `
  --manifest E:\Leafy-Open-Knowledge-Data\exports\wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.state.json `
  --output E:\Leafy-Open-Knowledge-Data\exports\taxonomy-coverage.json

leafy-ok validate-taxonomy-coverage E:\Leafy-Open-Knowledge-Data\exports\taxonomy-coverage.json
```

After a full harvest is finalized, the matching `.report.json` completion report can be supplied as `--manifest` with the final JSONL file. Partial or truncated exports cannot be presented as complete coverage: the manifest must prove the exact scope. The deterministic WFO-ID prefix remains a non-random scope and must not be described as a representative global sample. Family assignment follows only the pinned WFO parent hierarchy; unlinked usages and usages without a family ancestor remain unclassified.

The importer defaults to the new WDQS v2 endpoint (`https://query-next.wikidata.org/sparql`) and uses POST for bounded SPARQL queries. It sends a descriptive User-Agent, processes batches sequentially and retries transient errors using `Retry-After` when supplied. The previous v1 endpoint remains available during the transition; set `LEAFY_WDQS_ENDPOINT=v1` only if a temporary compatibility fallback is needed. The default v2 endpoint can be changed only through the allowlisted `v1`/`v2` selector.

Respect the service's current access policy and rate limits. The legacy v1 manual documents a 60-second query deadline, a 60-second per-client processing budget per minute and throttling after excessive failures; v2 publishes a different rate policy and may evolve. Do not copy v1 limits onto v2 or parallelize bulk harvesting to bypass limits. Read the [WDQS v2 API and endpoint guidance](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/API), the [WDQS user manual](https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual) and [Wikidata data-access guidance](https://www.wikidata.org/wiki/Wikidata:Data_access) before changing batch size or concurrency.

A successful importer run does not establish linguistic or botanical correctness. The JSONL output and companion report are a source snapshot, not an expert-reviewed global name list.

### Wikidata labels and aliases

Wikidata item labels and aliases can help discover additional language forms, including forms not represented by P1843. They are not imported as established vernacular names in the P1843 pipeline: labels may simply repeat the scientific binomial, may not have a source reference, and have different semantics. A future discovery-only export must keep them in a separate evidence class and exclude binomial-only values from vernacular coverage counts.

## Other source families

| Source | Intended role | Constraint |
|---|---|---|
| World Flora Online | Global plant taxonomic backbone | Keep WFO concepts and relations source-scoped. |
| Catalogue of Life / ChecklistBank | Alternative taxonomy and cross-check | Preserve release and checklist identity. |
| Wikidata | Multilingual common-name assertions and cross-source identifiers | CC0 structured data; community claims remain pending review. |
| GBIF ChecklistBank | Discover vernacular-name extensions | Verify each underlying checklist licence independently. |
| National/regional floras | Local names and regional context | Require explicit licence, provenance and community protocols. |
| Specialist botanical and linguistic resources | Underrepresented taxa, languages and scripts | Review provider terms, evidence and community expectations individually. |

GBIF exposes checklist taxon data including vernacular names; each underlying checklist remains independently licensed. A GBIF endpoint is not a blanket licence for all records returned. See https://techdocs.gbif.org/en/openapi/ and https://ipt.gbif.org/manual/en/ipt/latest/best-practices-checklists.

## Record requirements

Each assertion should include a stable assertion ID; source-scoped taxon reference; verbatim name; BCP 47 language tag where known; script and geographic scope where supplied; usage type; evidence and review status; provider, dataset, release, record ID, URL, retrieval date, licence, attribution and taxon-match method.

For linked taxonomic names, preserve the source identifier and relation status. When a synonym is linked to an accepted taxon, retain both IDs and the source's synonym relationship.

Do not infer a language from a country or a region from a language. One common name may refer to several species; homonyms must remain explicit.

## Indigenous and sensitive knowledge

Do not harvest or republish restricted Indigenous, sacred, medicinal, ceremonial or community-held knowledge merely because it appears online. Require compatible permission and follow community protocols, consent, attribution and benefit-sharing requirements. Provide a takedown/contact process. A public web page is not proof that community-held knowledge is unrestricted for bulk reuse.

## Quality gates

- No source record without source ID, retrieval timestamp and licence evidence.
- No machine translation promoted to an attested name.
- No automatic acceptance of ambiguous taxon matches.
- No duplicate suppression that destroys regional variants.
- Preserve all source statement references and synonym mappings.
- Publish reproducible counts by language, script, source, evidence class and review state.
- Report source coverage gaps and source bias; do not imply that missing records mean a language lacks plant names.
- Require independent review before promotion to `attested` or `expert_verified`.

## Roadmap

1. Publish the language-aware schema and source policy. **Done.**
2. Implement the WFO-linked Wikidata P1843 ingestion path. **Implemented; full harvest and external review remain pending.**
3. Add a separate discovery-only layer for Wikidata labels and aliases.
4. Add GBIF ChecklistBank names only from individually reviewed source datasets and licences.
5. Prioritize national floras, regional checklists and specialist resources with compatible rights.
6. Establish expert and community review, especially for underrepresented and Indigenous languages.
7. Publish incremental, versioned exports, coverage reports and queryable databases; keep large raw archives outside Git.
