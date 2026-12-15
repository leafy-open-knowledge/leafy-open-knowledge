# Botanical review guide for taxon crosswalk candidates

## Purpose and status

Use this guide to review candidate links between independently maintained taxonomic sources. A candidate is a lead for investigation, not a taxonomic assertion. The WFO–Catalogue of Life pilot remains research-only: all 100 candidates are pending review and none is an accepted crosswalk.

This workflow records evidence and disagreement without changing either source's identifiers, accepted status or taxon concept. Automated name matching, matching scores and identical name strings are never sufficient by themselves.

## Controlled decisions

Use exactly one value for each review decision:

| Decision | Meaning | Permitted outcome |
|---|---|---|
| `same_taxon_concept` | Evidence supports that both source records refer to the same taxonomic concept, within the stated source releases. | May be proposed as an identity crosswalk after the acceptance gate below. |
| `synonym_relationship` | One source record is treated as a synonym of the other, or both sources express a synonym relationship. | Record a typed synonym edge with direction and evidence; never label it identity. |
| `different_concepts` | Evidence supports distinct taxonomic concepts. | Reject this candidate pair. |
| `rank_mismatch` | The records represent different ranks or incompatible rank scopes. | Reject for this rank-specific crosswalk; investigate separately if useful. |
| `ambiguous` | Credible evidence conflicts or supports more than one interpretation. | Leave unresolved and escalate if a qualified reviewer can adjudicate. |
| `insufficient_evidence` | Available evidence does not justify a conclusion. | Abstain; do not infer equivalence from absence of contradiction. |

Do not create ad hoc decision labels. A blank decision means not reviewed, not a negative decision.

## Evidence to compare

For each source record (VASCAN, WFO and Catalogue of Life when present), inspect the pinned source release and, where available, authoritative taxonomic literature or nomenclatural references. Record the exact source identifiers and release versions.

1. **Nomenclatural identity:** full scientific name, authorship, basionym or combination history, nomenclatural status, hybrid marker and relevant nomenclatural code. Differences may be explainable, but must be explained.
2. **Taxon concept:** circumscription, included and excluded subordinate taxa, synonyms accepted by each source, and cited taxonomic treatment. This is the central question for `same_taxon_concept`.
3. **Classification context:** rank, parent taxon, family and placement in each source. A family match is supporting context only; classification can differ between authorities.
4. **Source status:** accepted, synonym, doubtful, unresolved or other source-native status. Preserve the source's exact status; do not translate it into an assumed universal status.
5. **Regional checklist context:** for VASCAN, retain its source taxon ID, accepted-name usage ID, parent, family, source citation and declared geographic scope. A VASCAN accepted name is not automatically equivalent to an accepted WFO or COL name.
6. **Evidence quality:** original publications and specialist revisions take precedence over copied aggregators or unreferenced matcher output. Record page, treatment, DOI or stable URL where possible.

A name match, authorship match, shared family, ChecklistBank `match=true`, or matcher type such as `variant` is not proof of concept identity. An accepted record in one source can correspond to a synonym in another without the concepts being identical.

## Review workflow

1. Open the candidate in the immutable release and verify every participating source identifier against its pinned release.
2. Review each source record independently before comparing them. Do not edit the source records.
3. Inspect the evidence above. Capture stable references, not just a search-result page or a statement such as "names match".
4. Enter one controlled value in `review_decision`, a concise `rationale`, `reviewed_at`, `reviewer_role` and `evidence_references` in the review worksheet. The second reviewer uses the corresponding `second_review_decision`, `second_reviewed_at`, `second_reviewer_role`, `second_evidence_references` and `second_rationale` fields when working in the CSV worksheet; the JSON packet stores these in a separate `second_review` object. For VASCAN-led three-source candidates, use the release-specific CSV because the generic WFO-COL template does not contain the VASCAN source fields.
5. A second qualified reviewer independently assesses every proposed `same_taxon_concept` or `synonym_relationship` decision. The second reviewer must not copy the first decision before completing their own assessment.
6. If the reviewers disagree, or either chooses `ambiguous` or `insufficient_evidence`, keep the candidate unresolved. A third qualified reviewer may adjudicate; record the disagreement and adjudication rather than overwriting either review.
7. Only after the acceptance gate is met may a reviewed relation be published in a separate, versioned crosswalk release. Keep the candidate report immutable.

A reviewer may abstain at any stage. Do not pressure reviewers to reach a positive match.

## Acceptance gate

An identity crosswalk can be published only when all of the following are true:

- Every participating source record and its exact release identifier are verified.
- The decision is `same_taxon_concept`, supported by explicit taxon-concept evidence and citations.
- Two independent qualified reviewers agree; otherwise a documented third-party adjudication resolves the disagreement.
- Rank and relationship type are compatible with the intended crosswalk.
- The published edge preserves both source identifiers, source versions, direction, decision history, evidence references, reviewer roles and review dates.
- Automated validation confirms schema, identifier uniqueness, provenance completeness and allowed decision values.

A `synonym_relationship` may be published only as a distinct, typed synonym edge with explicit direction and source context. It must not be collapsed into `same_taxon_concept` or used to overwrite either source's accepted taxon. A rejected or unresolved candidate must remain auditable.

## Recording requirements

Use `docs/templates/crosswalk-review-template.csv` as a working copy for WFO-COL pairs; do not edit the immutable pilot CSV in place. For the VASCAN-led three-source pilot, the release CSV is an immutable candidate worksheet, not a complete multi-review record. Keep its `vascan_taxon_id`, `vascan_accepted_name_usage_id`, WFO candidate list and COL candidate ID intact, and create one structured JSON review packet per candidate for the independent reviews and adjudication.

- Keep `wfo_id` and `col_match_id` exactly as supplied by their respective sources. For VASCAN-led candidates, also keep `vascan_taxon_id` and `vascan_accepted_name_usage_id` exactly as supplied.
- Record source release identifiers exactly (for this pilot: WFO Plant List 2026-06, Catalogue of Life Base dataset 317052 and VASCAN v37.17).
- Use ISO 8601 dates or timestamps in `reviewed_at`, `second_reviewed_at` and `adjudication_date`.
- Set `relationship_direction` to exactly one of `wfo_synonym_of_col`, `col_synonym_of_wfo` or `not_applicable`. Use a synonym direction only when supported by the source-native status and evidence; never infer direction from a name match.
- Use only these `adjudication_status` values: `not_required`, `pending`, `resolved` or `unresolved`. Use `resolved` only when a third reviewer has documented the resolution.
- Use stable evidence URLs, DOIs or bibliographic references. Separate multiple references with a pipe (`|`) in the CSV cell.
- State the reviewer's relevant expertise or role, not private contact details. A public project handle is sufficient for attribution.
- Keep the first and second reviews separate. Never replace the first review with the second.
- For adjudication, record the adjudicator in `adjudicator_id`, the date in `adjudication_date`, and the resolution and evidence in `adjudication_rationale`.
- If evidence is unavailable, state that explicitly and use `insufficient_evidence`.

For a structured JSON review packet, copy `examples/taxon-crosswalk-review.example.json` to a new file, replace every illustrative value, consult `schemas/v1/taxon-crosswalk-review.schema.json`, and validate it with `leafy-ok validate-crosswalk-review path/to/review.json`. In JSON, the first and second reviews each have their own `decision`, `relationship_direction`, `evidence_references` and `rationale`; this is deliberately different from the flattened CSV column names. The validator checks source endpoint references, distinct reviewer identities, second-review requirements for proposed positive relationships, and explicit adjudication when reviewers disagree. A valid record is structurally consistent; it is not an expert certification and does not publish a crosswalk.
