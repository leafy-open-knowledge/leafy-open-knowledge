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

## Wikidata

Wikidata structured data is released under CC0. It is a collaborative, multilingual secondary knowledge base; labels and aliases are claims, not automatically expert-verified botanical names. Any future import must preserve item IDs, language tags, statement references where relevant, retrieval time and exact properties used.

- https://www.wikidata.org/wiki/Wikidata:Data_access/en
- https://www.wikidata.org/wiki/Wikidata:Licensing

No bulk vernacular-name import is claimed in this release.

## GBIF and ChecklistBank

GBIF Taxon API exposes information from checklist datasets, including vernacular names. A GBIF endpoint is not a blanket licence for all records returned: inspect each source checklist's licence before reuse. Future ingestion must retain checklist key, dataset DOI/release, record identifier, source URL and licence.

- https://techdocs.gbif.org/en/openapi/
- https://techdocs.gbif.org/en/data-processing/taxonomy-interpretation

No bulk GBIF vernacular-name import is claimed in this release.

## Important limits

Taxonomic names and classifications change between releases. Identifiers are source-scoped unless a provider guarantees otherwise. Source data may contain incomplete relationships; Leafy reports these rather than inventing fixes.

No images, occurrence records, distribution statements, ecological traits, conservation statuses, medicinal uses or plant-health diagnoses are included in the WFO import. Any future source must be assessed separately.

This project is independent and is not affiliated with or endorsed by World Flora Online, Catalogue of Life, GBIF, Wikidata or the Royal Botanic Gardens, Kew.
