# VASCAN / WFO / Catalogue of Life candidate crosswalk pilot

Research-only candidate discovery. This release is not a validated crosswalk and must not be used to merge taxon concepts automatically.

## Scope

- 100 accepted VASCAN species, 10 species in each of 10 families.
- VASCAN v37.17 (2026-08-04), CC0 1.0, DOI https://doi.org/10.5886/zw3aqw. Its declared geographic scope is Canada, Greenland and Saint Pierre and Miquelon.
- World Flora Online Plant List 2026-06, CC0 1.0, DOI https://doi.org/10.5281/zenodo.20782718.
- Catalogue of Life COL26 Base, ChecklistBank dataset 317052, issued 2026-12-04, DOI https://doi.org/10.48580/dgzzv, CC BY 4.0.
- 100 COL API requests; 0 HTTP errors; all three providers retain their own identifiers.
- 0 automatic crosswalks; all records remain `pending_manual_review`.

## COL candidate classes

- `col_authorship_string_not_identical_manual_review`: 79
- `col_different_name_candidate_manual_review`: 3
- `col_exact_name_authorship_rank_candidate`: 8
- `col_rank_mismatch_do_not_crosswalk`: 2
- `col_synonym_candidate_manual_review`: 7
- `no_col_match_candidate`: 1

WFO exact-name candidates were found for 93 of 100 VASCAN species; 12 have multiple WFO exact-name candidates. WFO family conflicts: 0. COL family-name agreement: 99 of 100, but family agreement is not proof of concept identity.

The 79 `col_authorship_string_not_identical_manual_review` cases are literal string differences between VASCAN and COL authorship fields. They are not asserted to be true author conflicts: full author names and standardized abbreviations can differ. The raw strings are preserved for review.

## Interpretation rules

- Same scientific name does not prove same taxon concept.
- Source-native taxon IDs are never rewritten or collapsed.
- Accepted and synonym statuses remain source-specific.
- Rank mismatches must not be crosswalked.
- Authorship strings are compared literally only; no semantic author normalization is applied.
- VASCAN is regional; this sample must not be generalized to global plant coverage.
- No candidate is promoted to accepted crosswalk status without expert review and source evidence.

## Files

- `vascan-wfo-col26-base-crosswalk-review.json`: complete candidate report and source metadata.
- `vascan-wfo-col26-base-crosswalk-review.csv`: human-review worksheet with blank decision, reviewer and notes columns.
- `release-manifest.json` and `SHA256SUMS.txt`: provenance and integrity metadata.

The combined pilot is distributed under CC BY 4.0 to preserve the Catalogue of Life attribution requirement. VASCAN and WFO source data remain CC0 1.0.
