# Leafy Open Knowledge

**Open, provenance-aware botanical knowledge for software, research, and education.**

Leafy Open Knowledge is an independent open-source project for describing botanical observations and references in a structured, traceable, uncertainty-aware way.

Its central principle: **record what was observed, distinguish it from what is inferred, and make uncertainty explicit.**

## Why

Botanical information is often shared as unstructured text or flattened into labels that hide context. That makes observations hard to compare, evidence difficult to assess, and knowledge risky to reuse.

This project provides:
- A versioned data model for botanical observations.
- Explicit provenance: who recorded a record, when, and how.
- A separation between observations, interpretations, and hypotheses.
- Context fields for plant part, life stage, cultivation, and environment.
- Explicit uncertainty and missing-information fields.
- A valid way to say that evidence is insufficient.

## Project status

**Early-stage reference specification and validator.** The schema and API are versioned but have not yet been established as a community standard. Review the schema version and validation status before depending on a record.

## Core concepts

| Concept | Meaning |
|---|---|
| Observation | A directly recorded feature or event, with context |
| Interpretation | A reasoned reading of one or more observations |
| Hypothesis | A possible explanation that still needs testing |
| Evidence | A source, image, measurement, specimen, or field note |
| Provenance | Who or what supplied a record, when, and by which method |
| Uncertainty | What is unknown, ambiguous, incomplete, or disputed |
| Abstention | An explicit statement that available evidence is insufficient |

## Quick start

Python 3.10 or newer.

```bash
python -m pip install -e ".[dev]"
pytest
leafy-ok validate examples/observation.example.json
```

## Repository layout

- `schemas/v1/`: versioned JSON Schema.
- `examples/`: fictional illustrative records.
- `src/leafy_open_knowledge/`: Python validation helper and CLI.
- `docs/`: data principles and versioning policy.
- `tests/`: automated tests.

## Design principles

1. **Observation before explanation.** Store what was seen before assigning a cause.
2. **Traceability.** Preserve source, method, timestamp, and transformation history where available.
3. **Uncertainty is data.** Missing or ambiguous information must not be silently converted into certainty.
4. **No forced conclusion.** An unresolved record is valid when evidence is insufficient.
5. **Interoperability.** Prefer documented, versioned, machine-readable formats.
6. **Respect for rights and privacy.** Only contribute material you have the right to share; avoid personal or sensitive data.

## Scope and limitations

This repository is a public knowledge format and small reference validator. It is **not** the proprietary Leafy application or its diagnostic engine. It does not guarantee plant identification or diagnosis, replace expert assessment, or treat a model score as calibrated certainty.

No private Leafy source code, models, weights, datasets, prompts, credentials, services, or user data belong in this repository.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [the data principles](docs/data-principles.md), and [SECURITY.md](SECURITY.md) before submitting changes.

## Licensing

Code is MIT licensed. Original documentation and examples are CC BY 4.0 unless stated otherwise. Third-party material retains its original license and attribution requirements.
