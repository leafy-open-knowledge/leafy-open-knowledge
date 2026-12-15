# VASCAN vernacular-name release 2026-08-04 v1

This release contains source-preserving vernacular-name assertions from VASCAN (Database of Vascular Plants of Canada), version 37.17.

## Contents

- **vascan-2026-08-04-vernacular-v1.jsonl.gz**: 32,976 validated vernacular-name assertions.
- **vascan-2026-08-04-vernacular-v1.coverage.json**: language, evidence, reference and taxon coverage report.
- **build-report.json**: source checksum, row counts, duplicate handling and validation status.
- **release-manifest.json**: source identity, release, licence, output hashes and release metrics.
- **SHA256SUMS.txt**: checksums for every other file in this directory.

## Source and licence

- Dataset: Database of Vascular Plants of Canada (VASCAN), version 37.17.
- GBIF dataset key: 3f8a1297-3259-4700-91fc-acc4170b27ce.
- DOI: https://doi.org/10.5886/zw3aqw.
- Source archive: https://data.canadensys.net/ipt/archive.do?r=vascan.
- Licence: CC0 1.0 Universal — https://creativecommons.org/publicdomain/zero/1.0/.
- Attribution: Brouillet L (2026). Database of Vascular Plants of Canada (VASCAN). Version 37.17. Université de Montréal Biodiversity Centre. Checklist dataset https://doi.org/10.5886/zw3aqw.

The original Darwin Core Archive is not included in this repository. Its pinned SHA-256 and the embedded EML licence evidence are recorded in [the source manifest](../../sources/vascan-2026-08-04.json).

## Interpretation

The release contains 32,976 unique source assertions associated with 9,197 VASCAN taxon identifiers. It includes English and French names and preserves the source's preferred-name flag, taxon relationship, source citation, record URL and release metadata.

Every record is classified as source_attested and pending Leafy review. This means the assertion appears in a traceable source dataset; it does not mean Leafy has independently verified it or that it is expert-verified.

VASCAN taxon IDs are source-scoped and must not be interpreted as WFO IDs. The source's checklist-level geographic scope is not copied into individual name-usage locations. One exact duplicate vernacular extension row was counted and skipped by the importer.

## Reproduce and validate

From the repository root, after downloading the exact source archive to a location outside Git:

\`\`\`powershell
leafy-ok vascan import-vernacular --archive E:/Leafy-Open-Knowledge-Data/sources/vascan/2026-08-04/dwca-vascan-v37.17.zip --manifest data/sources/vascan-2026-08-04.json --output E:/Leafy-Open-Knowledge-Data/exports/vascan-2026-08-04-vernacular-v1.jsonl

leafy-ok validate-vernacular E:/Leafy-Open-Knowledge-Data/exports/vascan-2026-08-04-vernacular-v1.jsonl
leafy-ok coverage-vernacular E:/Leafy-Open-Knowledge-Data/exports/vascan-2026-08-04-vernacular-v1.jsonl --output E:/Leafy-Open-Knowledge-Data/exports/vascan-2026-08-04-vernacular-v1.coverage.json
leafy-ok validate-coverage E:/Leafy-Open-Knowledge-Data/exports/vascan-2026-08-04-vernacular-v1.coverage.json
\`\`\`

The importer verifies the source archive checksum and embedded EML title, publication date and CC0 declaration. It refuses to overwrite an existing output. A later source release requires a new reviewed manifest and a new release directory.
