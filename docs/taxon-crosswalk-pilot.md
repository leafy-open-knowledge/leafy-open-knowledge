# Taxon crosswalk candidate pilots

## Purpose

These pilots test candidate discovery between independently maintained plant taxonomies. They do not merge records, assert taxon equivalence or replace source-native identifiers.

## Pinned sources

- World Flora Online Plant List 2026-06, CC0 1.0, Zenodo DOI https://doi.org/10.5281/zenodo.20782718.
- Catalogue of Life COL26 Base, ChecklistBank dataset 317052, issued 2026-12-04, DOI https://doi.org/10.48580/dgzzv, CC BY 4.0.
- VASCAN v37.17, DOI https://doi.org/10.5886/zw3aqw, CC0 1.0, with declared scope Canada, Greenland and Saint Pierre and Miquelon.

The existing five-record Catalogue of Life reference snapshot is from the separate 2026-11-20 Extended Release (dataset 317037). Do not confuse that XR dataset with COL26 Base dataset 317052.

## Pilot A: WFO-led candidate discovery

[Published release](../data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1/). A deterministic sample of 100 WFO 2026-06 species across 10 families was queried against COL26 Base using `/dataset/317052/match/nameusage`.

Candidate classes:

- 76 same-name, same-authorship, same-rank candidates with accepted COL status.
- 2 same-name, same-authorship, same-rank candidates with an API issue.
- 7 COL synonym candidates.
- 6 different-name candidates.
- 5 same-name candidates with authorship differences.
- 4 rank mismatches, which must not be crosswalked.

## Pilot B: regional VASCAN-led three-source sample

[Published release](../data/releases/vascan-wfo-col26-base-crosswalk-2026-12-15-pilot-v1/). A deterministic sample of 100 accepted VASCAN species was selected as 10 species in each of 10 families: Caryophyllaceae, Cistaceae, Fabaceae, Haloragaceae, Lamiaceae, Linaceae, Polemoniaceae, Potamogetonaceae, Pteridaceae and Ranunculaceae. Each source name was looked up in the pinned local WFO 2026-06 database and queried against COL26 Base.

WFO candidate results:

- 76 single accepted-name candidates.
- 12 names with multiple exact WFO candidates.
- 4 WFO synonym candidates.
- 1 unlinked WFO name candidate.
- 7 names with no exact WFO candidate in the pinned release.

COL candidate results:

- 92 candidates with accepted COL status, 7 with synonym status and 1 without a COL candidate.
- 8 candidates with identical name, authorship string and rank.
- 79 with authorship strings that are not literally identical. This is not a claim of 79 true author conflicts: full names and standardized abbreviations can differ, and no semantic author normalization was applied.
- 3 different-name candidates and 2 rank mismatches.
- 97 of 100 have a COL candidate at species rank; all 97 share the VASCAN family name.

Both pilots created zero automatic crosswalks. All records remain pending manual review.

Validate both immutable releases locally with:

```powershell
python scripts/validate_crosswalk_release.py `
  data/releases/wfo-col26-base-crosswalk-2026-12-15-pilot-v1 `
  data/releases/vascan-wfo-col26-base-crosswalk-2026-12-15-pilot-v1
```

The validator checks release manifests, artifact hashes, source IDs, review states, and CSV/JSON consistency. CI runs the same check.

## Interpretation rules

1. A name string match is not proof of taxon concept identity.
2. Authorship and family agreement are supporting clues, not independent proof.
3. COL `synonym` and WFO `synonym` statuses must not be treated as accepted-name matches.
4. A candidate at a different rank must be excluded from a species crosswalk.
5. ChecklistBank `match=true` and raw matcher type values such as `variant` are API candidate-matching output, not synonymy assertions.
6. Authorship strings are preserved verbatim; literal string inequality is not semantic authorship disagreement.
7. Never overwrite WFO, COL or VASCAN identifiers with one another. Crosswalks, when eventually reviewed, must be explicit, typed, source-scoped and evidence-bearing.
8. VASCAN is regional; its results must not be generalized to global plant coverage.

## Next acceptance gate

Use the [botanical crosswalk review protocol](crosswalk-review-guide.md) and its [review worksheet](templates/crosswalk-review-template.csv). Reviewers must record source-versioned evidence, a controlled decision and a concise rationale. Proposed positive relationships require independent second review; disagreements remain unresolved until adjudicated. Do not edit either immutable pilot release in place: publish completed reviews as a new, versioned artifact.
