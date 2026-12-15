# Contributing

Thank you for helping make botanical knowledge more traceable and reusable.

## Before opening a change

- Open an issue for substantial schema, API or source changes.
- For a new dataset, use the "Propose a botanical data source" issue template before importing records.
- Keep observations separate from interpretations and hypotheses.
- Do not turn missing data into assumed facts.
- Include provider, dataset, release, source IDs, licence and attribution for every contributed dataset.
- Use fictional examples unless you have clear permission to share real records.
- Never submit private user data, credentials, unpublished datasets, restricted community knowledge or proprietary Leafy material.
- Do not promote machine translations or unreviewed community submissions to attested names.

## Development

    python -m pip install -e ".[dev]"
    pytest
    leafy-ok validate examples/observation.example.json
    leafy-ok validate-taxa data/taxa/catalogue-of-life-2026-11-20-xr.json
    leafy-ok wfo --help

## Pull requests

A useful pull request includes:
- The problem it solves and the intended users.
- Schema compatibility impact and versioning rationale.
- Tests or examples covering the change, including failure cases.
- Source, attribution and licence details for new content.
- Known limitations and unresolved questions.
- Commands run and their results.

Use the pull-request template. Keep changes focused and reviewable.

## Data quality

Prefer specific, reproducible descriptions. State method, language, geographic context and source. If a record does not support a reliable conclusion, preserve that uncertainty rather than guessing.

Taxonomic assertions must retain source-specific concepts. A vernacular name is not a scientific synonym. A machine-generated translation is not evidence that a name is used by a community.

## Review

Automated tests validate structure and invariants; they do not prove taxonomic or linguistic correctness. Changes affecting taxonomic acceptance, Indigenous names, language identification, licensing or sensitive knowledge may require independent specialist review before release. For candidate taxon crosswalks, follow the [botanical crosswalk review protocol](docs/crosswalk-review-guide.md) and use its [review worksheet](docs/templates/crosswalk-review-template.csv), preserving independent decisions and supporting evidence.

By contributing, you agree that your contributions are submitted under the repository's applicable licenses.
