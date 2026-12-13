# Taxon reference corpus

## Purpose

The taxon corpus is a versioned reference snapshot of scientific names and taxonomic classification. It is separate from field observations and does not describe the health, condition, distribution, ecology, cultivation requirements, or uses of a plant.

The first snapshot is stored at:

`data/taxa/catalogue-of-life-2026-11-20-xr.json`

It contains five species selected to exercise a small but useful spread of families and genera. Every record includes:
- A source-scoped taxon identifier and record identifier.
- Scientific name, authorship, rank, and taxonomic status.
- The classification supplied by the source release.
- A machine-readable source API URL and a human-facing taxon page URL.

## Source and reproducibility

The snapshot is pinned to Catalogue of Life release **2026-11-20 XR**, ChecklistBank dataset key `317037`, DOI [10.48580/dgzzc](https://doi.org/10.48580/dgzzc). Its source metadata and attribution are embedded in the snapshot.

To retrieve the same five name usages again:

```bash
python scripts/refresh_taxon_corpus.py
leafy-ok validate-taxa data/taxa/catalogue-of-life-2026-11-20-xr.json
```

The refresh script deliberately fails if the source dataset title, release, DOI, or reported licence changes, or if a requested name no longer resolves to exactly one accepted species record. It does not silently follow a newer release. A new source release requires a reviewed snapshot, updated metadata and tests.

## Interpretation

"Accepted" means accepted in the selected Catalogue of Life release. It is not a universal or permanent taxonomic truth. Other checklists may use different taxonomic circumscriptions or accepted names. Keep the provider, release, and source identifier with every reused record.

The initial corpus is a taxonomic name reference only. It must not be treated as evidence for plant identification, disease diagnosis, pest diagnosis, care advice, or any other biological conclusion.
