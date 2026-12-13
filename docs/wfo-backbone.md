# World Flora Online taxonomic backbone

## Pinned source

- Provider: World Flora Online Consortium.
- Release: 2026-06, issued 2026-06-21.
- Zenodo record: https://doi.org/10.5281/zenodo.20782718
- WFO source concept DOI: https://doi.org/10.5281/zenodo.7460141
- Archive: wfo_plantlist_2026-06.zip
- Licence declared by Zenodo: CC0 1.0 Universal.
- Archive MD5: 02f989b01b8eb142ec5934bd634b3876.
- Archive SHA-256 verified locally: 75f1ad1f371978c9e46f3044152c07ed276fe57be9fb9a15b3621b19cf231987.

WFO describes this as the consensus taxonomic backbone for its portal. Its description identifies nomenclatural sources including IPNI and Tropicos, and updates from expert networks and WCVP. See https://zenodo.org/records/20782718.

## Build locally

Python 3.10 or newer. Install the package, then run:

    python -m pip install -e .
    leafy-ok wfo fetch --cache-dir E:\Leafy-Open-Knowledge-Data\raw\wfo-2026-06
    leafy-ok wfo build --archive E:\Leafy-Open-Knowledge-Data\raw\wfo-2026-06\wfo_plantlist_2026-06.zip --output E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3
    leafy-ok wfo stats --database E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3
    leafy-ok wfo search --database E:\Leafy-Open-Knowledge-Data\build\wfo-2026-06.sqlite3 --query "Quercus ilex"

The importer verifies the pinned release, source record, licence, archive size and checksum before downloading. The build preserves source IDs and relations, stores provenance metadata, creates indexed SQLite tables and writes a JSON report. It refuses to overwrite an existing database by default.

## What the counts mean

| Record type | Rows |
|---|---:|
| Scientific-name records | 1,663,770 |
| Taxon concepts | 454,688 |
| Synonym usages | 1,026,322 |
| Bibliographic references | 2,549,185 |
| Type-material records | 353,745 |

These are separate entity types, not unique accepted species counts. Taxon records include multiple ranks.

## Integrity report

The local build reported zero missing taxon names, zero missing synonym names, zero synonyms without an accepted taxon target, and zero accepted/synonym name-ID collisions. It reported one taxon with a missing parent link, 182,760 names without an accepted-taxon or synonym relationship in the exported tables, and 1,554 type-material records whose name IDs were not present in the name table. These are source-data warnings; Leafy preserves them rather than inventing relationships.

The database is source-faithful, not a claim that every source record is complete or error-free. Consult the JSON build report.

## Scope and rights

This is a plant taxonomy backbone. It is not a global dataset of all life, all common names, all languages, cultivars or biodiversity observations. The WFO scientific-name backbone alone does not provide complete multilingual vernacular coverage. That requires separate, independently licensed and quality-controlled datasets.

The Zenodo record declares CC0 1.0 for the WFO package. Retain the source DOI and citation metadata. Do not assume this licence applies to unrelated linked resources or other providers' datasets.
