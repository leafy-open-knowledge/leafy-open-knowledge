# Taxon crosswalk candidate pilot

## Purpose

This pilot tests candidate discovery between two independently maintained plant taxonomies. It does not merge records, assert taxon equivalence or replace source-native identifiers.

## Pinned sources

- World Flora Online Plant List 2026-06, CC0 1.0, Zenodo DOI https://doi.org/10.5281/zenodo.20782718.
- Catalogue of Life COL26 Base, ChecklistBank dataset 317052, issued 2026-12-04, DOI https://doi.org/10.48580/dgzzv, CC BY 4.0.

The existing five-record Catalogue of Life reference snapshot is from the separate 2026-11-20 Extended Release (dataset 317037). Do not confuse that XR dataset with COL26 Base dataset 317052.

## Sample and method

All WFO 2026-06 species name usages were ordered by WFO taxon ID, shuffled with Python random seed `20261215`, and sampled as 10 species from each of 10 families. Each of the 100 names was queried against the pinned COL Base `/match/nameusage` endpoint. Candidate name, authorship, rank, COL accepted/synonym status, family, raw matcher type and issues were retained.

## Results

The candidate report is available in [the immutable research release](../data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1/). The 100 returned candidates divide into:

- 76 same-name, same-authorship, same-rank candidates with accepted COL status.
- 2 same-name, same-authorship, same-rank candidates with an API issue.
- 7 COL synonym candidates.
- 6 different-name candidates.
- 5 same-name candidates with authorship differences.
- 4 rank mismatches, which must not be crosswalked.

No automatic crosswalk was created. All candidates remain pending manual review.

## Interpretation rules

1. A name string match is not proof of taxon concept identity.
2. Authorship and family agreement are supporting clues, not independent proof.
3. COL `synonym` status must not be treated as an accepted-name match.
4. A candidate at a different rank must be excluded from a species crosswalk.
5. ChecklistBank `match=true` and raw matcher type values such as `variant` are API candidate-matching output, not synonymy assertions.
6. Never overwrite WFO or COL identifiers with one another. Crosswalks, when eventually reviewed, must be explicit, typed, source-scoped and evidence-bearing.

## Next acceptance gate

Before a crosswalk is accepted, a botanical reviewer must adjudicate a stratified sample using source citations and classification context. The next experiment may compare VASCAN only within its declared Canada/Greenland/Saint Pierre and Miquelon checklist scope. It must not be treated as a global backbone.
