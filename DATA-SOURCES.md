# Data sources and attribution

Each source release and licence is kept separate. A licence on one dataset does not grant rights to another provider's records, linked images, literature or downstream resources.

## World Flora Online Plant List 2026-06

The local plant taxonomic backbone is derived from the World Flora Online Plant List 2026-06 ColDP package.

- Zenodo record DOI: https://doi.org/10.5281/zenodo.20782718
- WFO source concept DOI: https://doi.org/10.5281/zenodo.7460141
- Release date: 2026-06-21.
- Licence declared by Zenodo: CC0 1.0 Universal.
- Archive checksum and local counts: docs/wfo-backbone.md.

Suggested citation: World Flora Online Consortium (2026). World Flora Online Plant List June 2026. https://doi.org/10.5281/zenodo.20782718.

WFO describes this as its consensus taxonomic backbone and explains that names and updates come from nomenclatural and expert-network contributors. Leafy preserves WFO identifiers and relations; it does not claim independent taxonomic endorsement.

## Catalogue of Life taxon reference snapshot

The initial small taxon reference corpus is derived from Catalogue of Life release 2026-11-20 XR (ChecklistBank dataset key 317037, DOI https://doi.org/10.48580/dgzzc), retrieved through the public ChecklistBank API on 2026-12-13.

It contains five accepted species name usages: Olea europaea L.; Quercus ilex L.; Lavandula angustifolia Mill.; Pinus pinea L.; Salvia rosmarinus Spenn.

The source dataset metadata reports a CC BY licence. Catalogue of Life data pages state CC BY 4.0 unless otherwise indicated. Attribution and licence URL are preserved in the JSON corpus.

Suggested attribution: Catalogue of Life (2026). Catalogue of Life, 2026-11-20 XR. https://doi.org/10.48580/dgzzc. Accessed via ChecklistBank API on 2026-12-13.

## Wikidata structured botanical names

Wikidata structured data is released under CC0 1.0. The importer uses the World Flora Online identifier property P7715 to link taxon items to the pinned WFO 2026-06 backbone, and the taxon common name property P1843 to retrieve language-tagged vernacular-name claims.

Imported assertions preserve the Wikidata item and statement identifiers, language tag, statement rank, available reference nodes, stated-in identifiers, reference URLs and retrieval timestamp. WFO synonym usages retain their source identifier and accepted WFO target; name usages without an accepted/synonym relation remain explicitly unresolved. Imported Wikidata claims remain `community_contributed` and `pending`; a Wikidata reference does not imply independent review by this project.

The importer, JSONL validator and deterministic language/evidence coverage report are implemented. A bounded pilot queried 500 accepted WFO identifiers and produced 715 assertions across 98 taxa; the pinned JSONL and report are in `data/vernacular/`. A complete global harvest and independent expert review have not yet been completed. Wikidata labels and aliases are not included in the P1843 vernacular-name corpus because they may be scientific binomials or unsupported claims; a future discovery layer will keep them separate.

- P7715: https://www.wikidata.org/wiki/Property:P7715
- P1843: https://www.wikidata.org/wiki/Property:P1843
- Licence: https://www.wikidata.org/wiki/Wikidata:Licensing
- Data access: https://www.wikidata.org/wiki/Wikidata:Data_access
- WDQS v2 API: https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/API
- WDQS v2 endpoint: https://query-next.wikidata.org/sparql
- WDQS v1 transition endpoint: https://query.wikidata.org/sparql (legacy availability through June 2027; service degradation may begin in February 2027, so migration is recommended).
- WDQS usage limits and access policy: https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual

The importer defaults to WDQS v2. Set `LEAFY_WDQS_ENDPOINT=v1` only as an explicit temporary compatibility override; unsupported endpoint values are rejected. The importer retrieves statements and references in separate sequential requests, spaces reference queries by at least 0.5 seconds, sends an explicit server-side timeout and surfaces HTTP 504 rather than retrying the same expensive query. Bulk harvesting must remain sequential, bounded, resumable and responsive to HTTP 429 / `Retry-After`.

Wikidata's structured data is CC0; linked images, non-structured page text and external references retain their own rights and are not imported by this pipeline.

## GBIF and ChecklistBank

GBIF Taxon API exposes information from checklist datasets, including vernacular names. A GBIF endpoint is not a blanket licence for all records returned: inspect each source checklist's licence before reuse. Future ingestion must retain checklist key, dataset DOI/release, record identifier, source URL and licence.

- https://techdocs.gbif.org/en/openapi/
- https://techdocs.gbif.org/en/data-processing/taxonomy-interpretation

No bulk GBIF vernacular-name import is claimed in this release.

## Important limits

Taxonomic names and classifications change between releases. Identifiers are source-scoped unless a provider guarantees otherwise. Source data may contain incomplete relationships; Leafy reports these rather than inventing fixes.

No images, occurrence records, distribution statements, ecological traits, conservation statuses, medicinal uses or plant-health diagnoses are included in the WFO import. Any future source must be assessed separately.

This project is independent and is not affiliated with or endorsed by World Flora Online, Catalogue of Life, GBIF, Wikidata or the Royal Botanic Gardens, Kew.
