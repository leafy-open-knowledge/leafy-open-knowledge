# Wikidata P1843 / WFO 2026-06 ? full harvest release candidate

This versioned bundle contains the complete WFO 2026-06 name-usage identifier pass and the Wikidata P1843 assertions retrieved for those identifiers.

## Files

- `wikidata-p1843-wfo-2026-06-full-harvest-v2.jsonl.gz` ? compressed JSONL assertion export.
- `harvest-report.json` ? completion manifest and source-level counts.
- `language-coverage.json` ? validated language, script-tag, reference and evidence coverage report.
- `taxonomy-coverage.json` ? validated family, rank and language-by-family coverage report.
- `vernacular-name.schema.json` ? schema for each assertion record.
- `release-manifest.json` and `SHA256SUMS.txt` ? file inventory and integrity checks.

## Use

Decompress the JSONL with `gzip -d` or Python's `gzip` module, then validate it with `leafy-ok validate-vernacular <file.jsonl>`. The taxonomy coverage report is tied to WFO Plant List 2026-06; build that exact pinned backbone before reproducing taxonomy-aware metrics.

## Evidence and limitations

Every imported P1843 assertion remains `community_contributed` and `pending`; a Wikidata reference is preserved evidence, not independent verification. This harvest queried all 1,663,770 WFO name usages and produced 278,174 assertions. It does not establish that the dataset is complete, representative, or expert-verified. Language-tag variants are not counts of distinct language communities. Missing claims must not be interpreted as absence of vernacular names.

The Wikidata-derived data is CC0 1.0. The linked WFO 2026-06 backbone is separately available from its Zenodo record and is also declared CC0 1.0. Referenced third-party works are not redistributed.

**Status: release candidate; public publication is pending the Git push.**
