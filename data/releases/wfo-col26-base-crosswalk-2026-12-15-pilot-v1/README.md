# WFO / Catalogue of Life candidate crosswalk pilot

This is a research-only candidate-discovery sample. It is not a validated crosswalk and must not be used to merge taxon concepts automatically.

## Scope

- 100 WFO 2026-06 accepted species name usages, stratified across 10 families.
- Catalogue of Life COL26 Base, ChecklistBank dataset 317052, issued 2026-12-04, DOI https://doi.org/10.48580/dgzzv.
- Candidate discovery through the ChecklistBank `/dataset/317052/match/nameusage` endpoint.
- Retrieval timestamp and WFO database checksum are recorded in the JSON report.
- 0 automatic crosswalks were created; all 100 records remain `pending_manual_review`.

## Candidate classes

- `col_synonym_candidate_manual_review`: 7
- `different_name_candidate_manual_review`: 6
- `exact_name_authorship_rank_candidate_pending`: 76
- `exact_name_authorship_rank_candidate_with_issue`: 2
- `rank_mismatch_do_not_crosswalk`: 4
- `same_name_authorship_difference_manual_review`: 5

The COL candidate status counts are also recorded in the JSON. In particular, a COL `synonym` is not an accepted-name match. Four returned candidates have a rank mismatch and are explicitly marked `rank_mismatch_do_not_crosswalk`.

## Important interpretation rules

- Equal scientific-name strings do not prove taxon concept identity.
- Matching authorship and family are supporting clues, not independent proof.
- ChecklistBank `match=true` and its raw match `type` are candidate-matching output, not a taxonomic synonymy assertion.
- Rank mismatch, COL synonym status, different names, author differences and API issues require manual botanical review.
- No WFO or COL identifier is rewritten, collapsed or replaced.

## Sources and licences

- World Flora Online Plant List 2026-06: CC0 1.0; source DOI https://doi.org/10.5281/zenodo.20782718.
- Catalogue of Life COL26 Base: API licence field `cc by`; CC BY 4.0, https://creativecommons.org/licenses/by/4.0/; dataset DOI https://doi.org/10.48580/dgzzv. Suggested attribution: Catalogue of Life Foundation (2026), COL26 Base, ChecklistBank dataset 317052.

This combined pilot is distributed under CC BY 4.0 to preserve the Catalogue of Life attribution requirement. Software in the repository remains MIT-licensed.

## Files

- `wfo-col26-base-crosswalk-review.json`: complete machine-readable candidate report and source metadata.
- `wfo-col26-base-crosswalk-review.csv`: human-review worksheet with blank decision, reviewer and notes columns.
- `release-manifest.json` and `SHA256SUMS.txt`: provenance and integrity metadata.

This pilot covers WFO and COL Base only. VASCAN is a regional checklist and was not used as a global taxonomic backbone. The 100-name experiment is not a representative accuracy benchmark and has not been independently reviewed.
