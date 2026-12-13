# Contributing

Thank you for helping make botanical knowledge more traceable and reusable.

## Before opening a change

- Open an issue for substantial schema or API changes.
- Keep observations separate from interpretations and hypotheses.
- Do not turn missing data into assumed facts.
- Include provenance and licensing information for contributed material.
- Use fictional examples unless you have clear permission to share real records.
- Never submit private user data, credentials, unpublished datasets, or proprietary Leafy material.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
leafy-ok validate examples/observation.example.json
```

## Pull requests

A useful pull request includes:
- The problem it solves and the intended users.
- Schema compatibility impact and versioning rationale.
- Tests or examples covering the change.
- Source, attribution, and license details for new content.
- Known limitations and unresolved questions.

## Data quality

Prefer specific, reproducible descriptions. State the method and context. If a record does not support a reliable conclusion, preserve that uncertainty rather than guessing.

By contributing, you agree that your contributions are submitted under the repository's applicable licenses.
