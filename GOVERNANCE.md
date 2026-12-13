# Governance

## Current project stage

Leafy Open Knowledge is an early-stage, maintainer-led open-source project. The repository owner currently coordinates releases, source acceptance, issue triage and pull-request review. No external institution or expert group is represented as a project maintainer unless that role is explicitly agreed and documented.

## Decision principles

1. Reproducibility and source traceability take precedence over record volume.
2. Source-specific taxonomic concepts remain distinct unless a documented crosswalk justifies a mapping.
3. No data enters a release without a recorded source, release, identifier and licence assessment.
4. Machine-generated translations are not accepted as attested vernacular names.
5. Unresolved and conflicting evidence remains visible.
6. Changes to public schemas follow semantic versioning and include migration notes where needed.
7. Sensitive or community-held knowledge is not ingested without appropriate permission and protocol.

## Contributions

Small fixes may be submitted directly as pull requests. New datasets, source integrations, schema changes and large imports should begin with an issue describing the use case, source authority, licence, release cadence, identifiers and quality risks.

Maintainers may request independent review for taxonomic, linguistic, legal or data-quality changes. A passing CI run does not replace expert review.

## Releases

Each release should include:
- Version and changelog.
- Source manifest and citations.
- Licence and attribution audit.
- Reproducible tests and build instructions.
- Known limitations and integrity report.
- Checksums for generated release artifacts.

## Conflicts and appeals

When maintainers disagree about a taxonomic or linguistic assertion, preserve both source-scoped records and document the disagreement. Do not resolve a scientific disagreement by silently overwriting one source with another. Contributors may request reconsideration by opening an issue with supporting sources.
