# Data sources and attribution

Each provider and dataset release remains independently identifiable. A licence on one dataset does not grant rights to another provider's records, linked images, literature or downstream resources. Taxon identifiers are source-scoped unless the provider explicitly guarantees global uniqueness.

## World Flora Online Plant List 2026-06

The local plant taxonomic backbone is derived from the World Flora Online Plant List 2026-06 ColDP package.

- Zenodo record DOI: https://doi.org/10.5281/zenodo.20782718
- WFO source concept DOI: https://doi.org/10.5281/zenodo.7460141
- Release date: 2026-06-21.
- Licence declared by Zenodo: CC0 1.0 Universal.
- Archive checksum and local counts: [WFO backbone guide](docs/wfo-backbone.md).

Suggested citation: World Flora Online Consortium (2026). World Flora Online Plant List June 2026. https://doi.org/10.5281/zenodo.20782718.

WFO describes this as its consensus taxonomic backbone and explains that names and updates come from nomenclatural and expert-network contributors. Leafy preserves WFO identifiers and relations; it does not claim independent taxonomic endorsement.

## Catalogue of Life taxon reference snapshot

The initial small taxon reference corpus is derived from Catalogue of Life release 2026-11-20 XR (ChecklistBank dataset key 317037, DOI https://doi.org/10.48580/dgzzc), retrieved through the public ChecklistBank API on 2026-12-13.

It contains five accepted species name usages: Olea europaea L.; Quercus ilex L.; Lavandula angustifolia Mill.; Pinus pinea L.; Salvia rosmarinus Spenn.

The source dataset metadata reports a CC BY licence. Catalogue of Life data pages state CC BY 4.0 unless otherwise indicated. Attribution and licence URL are preserved in the JSON corpus.

Suggested attribution: Catalogue of Life (2026). Catalogue of Life, 2026-11-20 XR. https://doi.org/10.48580/dgzzc. Accessed via ChecklistBank API on 2026-12-13.

## Catalogue of Life COL26 Base release used for crosswalk research

A separate 100-name candidate-discovery experiment queries the expert-curated Catalogue of Life Base release, not the Extended Release used by the five-record taxon reference snapshot above.

- Release alias: `COL26 Base`.
- ChecklistBank dataset key: `317052`.
- Issued: 2026-12-04.
- DOI: https://doi.org/10.48580/dgzzv.
- ChecklistBank API licence field: `cc by`; the Catalogue of Life site states CC BY 4.0 unless otherwise indicated.
- Licence: https://creativecommons.org/licenses/by/4.0/.
- API used: https://api.checklistbank.org/dataset/317052/match/nameusage.

Suggested attribution: Catalogue of Life Foundation (2026). Catalogue of Life COL26 Base. ChecklistBank dataset 317052. https://doi.org/10.48580/dgzzv.

The reproducible WFO-COL candidate pilot is published in [the crosswalk research release](data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1/). It contains 100 WFO species across 10 families. The API returns candidate matches only; no crosswalks are automatically created and every row remains pending manual review. COL synonym status, rank, authorship and match issues are retained separately.

## Wikidata structured botanical names

Wikidata structured data is released under CC0 1.0. The importer uses the World Flora Online identifier property P7715 to link taxon items to the pinned WFO 2026-06 backbone, and the taxon common name property P1843 to retrieve language-tagged vernacular-name claims.

The complete harvest traversed all **1,663,770** WFO 2026-06 name-usage identifiers in 3,328 sequential batches and produced **278,174** P1843 assertion-to-WFO mappings.

- 100,613 distinct WFO name usages have at least one assertion.
- 354 BCP 47 tags, including script and region variants, represent 304 primary language subtags.
- 266,231 assertions have at least one source reference, represented by 355,799 reference rows and 47,268 unique reference nodes.
- 194,292 assertions contain non-ASCII characters.
- Zero duplicate assertion identifiers; 449 source statements map to multiple WFO name usages.
- All imported records remain `community_contributed` and `pending`.

The compressed full-harvest JSONL, completion manifest, schema and validated language/taxonomy coverage reports are packaged in [the v1 data release](data/releases/wikidata-p1843-wfo-2026-06-full-v1/). The release manifest and `SHA256SUMS.txt` provide file-level integrity checks. The uncompressed source JSONL and WFO SQLite database remain outside Git; the committed gzip archive is the public data artifact.

A Wikidata reference is preserved evidence, not independent botanical or linguistic verification. The full WFO identifier universe was queried, but the Wikidata claims remain incomplete, source-biased and unverified by this project. A missing claim is not evidence that a language or community lacks a plant name. Wikidata labels and aliases are not included in the P1843 vernacular corpus because they may be scientific binomials or unsupported claims.

- P7715: https://www.wikidata.org/wiki/Property:P7715
- P1843: https://www.wikidata.org/wiki/Property:P1843
- Licence: https://www.wikidata.org/wiki/Wikidata:Licensing
- Data access: https://www.wikidata.org/wiki/Wikidata:Data_access
- WDQS v2 API: https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/API
- WDQS v2 endpoint: https://query-next.wikidata.org/sparql
- WDQS v1 transition endpoint: https://query.wikidata.org/sparql (legacy availability through June 2027; service degradation may begin in February 2027, so migration is recommended).
- WDQS usage limits and access policy: https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual

The importer defaults to WDQS v2. Set `LEAFY_WDQS_ENDPOINT=v1` only as an explicit temporary compatibility override; unsupported endpoint values are rejected. The importer retrieves statements and references in separate sequential requests, spaces reference queries by at least 0.5 seconds, sends an explicit server-side timeout and surfaces HTTP 504 rather than retrying the same expensive query. Bulk harvesting must remain sequential, bounded, resumable and responsive to HTTP 429 / `Retry-After`.

## VASCAN — Database of Vascular Plants of Canada

VASCAN is an independently maintained regional checklist published by the Université de Montréal Biodiversity Centre and Canadensys. It is included as a separate source, not merged into WFO taxonomy.

- GBIF dataset key: `3f8a1297-3259-4700-91fc-acc4170b27ce`
- DOI: https://doi.org/10.5886/zw3aqw
- Release: version 37.17, published 2026-08-04.
- Source archive: https://data.canadensys.net/ipt/archive.do?r=vascan
- Licence: CC0 1.0 Universal, declared in both the GBIF registry metadata and embedded EML rights statement.
- Licence terms: https://creativecommons.org/publicdomain/zero/1.0/
- Pinned archive SHA-256: `b613ddda9e790cd7698760546f044420fc98d59be77bd50f0465242601515334`
- Machine-readable source manifest: [data/sources/vascan-2026-08-04.json](data/sources/vascan-2026-08-04.json).

Suggested citation and attribution: Brouillet L (2026). Database of Vascular Plants of Canada (VASCAN). Version 37.17. Université de Montréal Biodiversity Centre. Checklist dataset https://doi.org/10.5886/zw3aqw.

The pinned Darwin Core Archive contains 33,755 taxon rows (10,905 accepted and 22,850 synonyms) and 32,977 vernacular-name extension rows. After skipping one exact duplicate extension row, the importer emits **32,976** unique source assertions associated with **9,197** source taxon identifiers. The source supplies English and French language codes and an explicit preferred-name flag. 32,792 of the 32,977 vernacular rows carry a per-name source citation; 185 do not.

The checklist's declared geographic scope is Canada, Greenland and Saint Pierre and Miquelon. That is dataset-level scope, not evidence that each individual vernacular name is used throughout all three regions. The archive's numeric taxon identifiers are VASCAN identifiers and must never be treated as WFO identifiers. Five synonym target identifiers are not represented as taxon rows in this archive; their source target IDs are preserved, not silently remapped.

Imported records use the evidence class `source_attested` and remain `pending` Leafy review. This means the assertion is explicitly published by a traceable source but has not yet passed this project's independent review process. It is not labelled expert-verified. The source-native extension-to-taxon link is not a crosswalk to another taxonomy.

The source archive is stored outside Git. Only the source manifest, importer, validation rules and tests belong in the repository; derived JSONL and SQLite indexes are generated locally.

## Three-source VASCAN / WFO / Catalogue of Life candidate pilot

A second research sample compares 100 accepted VASCAN species across 10 regional families with the pinned WFO 2026-06 database and Catalogue of Life COL26 Base.

- Release: [vascan-wfo-col26-base-crosswalk-2026-12-15-pilot-v1](data/releases/vascan-wfo-col26-base-crosswalk-2026-12-15-pilot-v1/).
- VASCAN: v37.17, CC0 1.0, DOI https://doi.org/10.5886/zw3aqw; geographic scope Canada, Greenland and Saint Pierre and Miquelon.
- WFO: 2026-06, CC0 1.0, DOI https://doi.org/10.5281/zenodo.20782718.
- Catalogue of Life: COL26 Base, ChecklistBank dataset 317052, issued 2026-12-04, DOI https://doi.org/10.48580/dgzzv, CC BY 4.0.

The release preserves all three source-native identifiers, names, ranks, status values, authorship strings and family evidence. It creates zero automatic crosswalks. Every candidate remains pending manual review. Authorship string differences are literal comparisons only; full names and standardized abbreviations are not semantically normalized. VASCAN's regional scope must not be generalized to global coverage.

## GBIF and ChecklistBank

GBIF Taxon API and ChecklistBank expose data from many checklist datasets, including vernacular names. A GBIF endpoint is not a blanket licence for all records returned: inspect the licence and attribution requirements of each source checklist before reuse. Preserve each checklist key, DOI, release, record identifier, source URL, licence evidence and retrieval timestamp.

- https://techdocs.gbif.org/en/openapi/
- https://techdocs.gbif.org/en/data-processing/taxonomy-interpretation
- https://www.gbif.org/terms

VASCAN is one admitted CC0 checklist source. No other GBIF checklist is included unless its individual licence and metadata are reviewed and pinned.

## Important limits

Taxonomic names and classifications change between releases. Identifiers remain source-scoped unless a provider guarantees otherwise. Source data may contain incomplete relationships; Leafy reports these rather than inventing fixes.

No images, occurrence records, distribution statements, ecological traits, conservation statuses, medicinal uses or plant-health diagnoses are included in the current local name-search index. Future sources must be assessed separately, including their rights, sensitivity and community protocols.

This project is independent and is not affiliated with or endorsed by World Flora Online, Catalogue of Life, GBIF, Wikidata, Canadensys or the Royal Botanic Gardens, Kew.
