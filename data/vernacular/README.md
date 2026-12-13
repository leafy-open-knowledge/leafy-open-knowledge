# Pinned Wikidata vernacular-name pilot

This directory contains a bounded, reproducible pilot snapshot, not a complete plant-name corpus.

## Snapshot

- Retrieved: 2026-12-13.
- Taxonomic backbone: World Flora Online Plant List 2026-06.
- Query scope: 500 accepted WFO name identifiers.
- Selection: 20 deliberately selected known species plus 480 additional accepted WFO taxa in ascending WFO identifier order.
- Imported assertions: 715 P1843 claims across 98 of the 500 queried taxa.
- Language metadata: 87 distinct BCP 47 tags representing 79 primary language subtags.
- Evidence: 650 assertions include at least one source reference; 879 reference rows and 168 unique reference-node identifiers are preserved.
- Review: every imported claim is `community_contributed` and `pending`. No independent botanical or linguistic review is claimed.
- Identity: each assertion ID identifies one Wikidata statement × WFO name-usage mapping. The same source statement may legitimately occur more than once when linked to different WFO identifiers; an exact duplicate mapping is rejected.

## Files

- `wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl`: source-attributed assertion records.
- `wikidata-p1843-wfo-2026-06-500-id-pilot.report.json`: importer run report.
- `wikidata-p1843-wfo-2026-06-500-id-pilot.coverage.json`: deterministic language, taxon, evidence and integrity summary.

## Licence and interpretation

Wikidata structured data is CC0 1.0. The linked WFO 2026-06 backbone package is also declared CC0 1.0 by its source record. External URLs and referenced works retain their own rights; their content is not reproduced here.

The pilot is deterministic but not random or globally representative. Missing assertions do not prove that a taxon lacks vernacular names. Distinct BCP 47 tags are not counts of distinct language communities. Every claim remains pending until reviewed under the project's evidence policy.

Regenerate the coverage report with:

```sh
leafy-ok coverage-vernacular wikidata-p1843-wfo-2026-06-500-id-pilot.jsonl --output coverage.json
leafy-ok validate-coverage coverage.json
```
