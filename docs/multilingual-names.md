# Multilingual botanical names

## Objective

Build a global, multilingual layer of documented vernacular plant names linked to stable, source-scoped taxon concepts. Preserve regional usage rather than flattening it into one universal answer.

Use BCP 47 language tags whenever supported by the source. Preserve original spelling and script. Store transliterations and normalized search forms separately; never replace the source form.

## Evidence classes

- attested: explicitly present in a traceable source.
- expert_verified: reviewed by an accountable botanical or language expert, with review evidence.
- community_contributed: submitted and awaiting independent review.
- machine_transliterated: deterministic derived form.
- machine_translated: discovery hint only, never an attested vernacular name.

Only attested and expert_verified records are eligible for default display as established vernacular names.

## Source separation

Never merge source taxonomies into an implicit truth. Each taxon mapping retains provider, provider taxon ID, dataset/release, retrieval timestamp, match method and confidence. Ambiguous matches remain unresolved.

| Source | Intended role | Constraint |
|---|---|---|
| World Flora Online | Global plant taxonomic backbone | Keep WFO concepts and relations source-scoped. |
| Catalogue of Life / ChecklistBank | Alternative taxonomy and cross-check | Preserve release and checklist identity. |
| Wikidata | Multilingual labels and cross-source identifiers | CC0 structured data; statements may be incomplete or unsourced. |
| GBIF ChecklistBank | Discover vernacular-name extensions | Verify each underlying checklist licence independently. |
| National/regional floras | Local names and regional context | Require explicit licence, provenance and community protocols. |

Wikidata structured data is CC0, but its statements remain collaborative claims requiring quality checks. GBIF exposes checklist taxon data including vernacular names; each underlying checklist remains independently licensed. See https://www.wikidata.org/wiki/Wikidata:Data_access/en, https://www.wikidata.org/wiki/Wikidata:Licensing and https://techdocs.gbif.org/en/openapi/.

## Record requirements

Each assertion should include a stable assertion ID; source-scoped taxon reference; verbatim name; BCP 47 language tag where known; script and geographic scope where supplied; usage type; evidence and review status; provider, dataset, release, record ID, URL, retrieval date, licence, attribution and taxon-match method.

Do not infer a language from a country or a region from a language. One common name may refer to several species; homonyms must remain explicit.

## Indigenous and sensitive knowledge

Do not harvest or republish restricted Indigenous, sacred, medicinal, ceremonial or community-held knowledge merely because it appears online. Require compatible permission and follow community protocols, consent, attribution and benefit-sharing requirements. Provide a takedown/contact process.

## Quality gates

- No source record without source ID and licence evidence.
- No machine translation promoted to an attested name.
- No automatic acceptance of ambiguous taxon matches.
- No duplicate suppression that destroys regional variants.
- Publish reproducible counts by language, script, source, evidence class and review state.
- Preserve raw source values and transformation history.

## Roadmap

1. Publish the language-aware schema and source policy.
2. Build an auditable Wikidata ingestion path for CC0 labels, aliases and identifiers.
3. Add GBIF ChecklistBank names only from datasets with verified compatible licences.
4. Prioritize national floras and authoritative regional datasets.
5. Establish expert and community review, especially for underrepresented and Indigenous languages.
6. Publish incremental, versioned exports and queryable databases; keep large raw archives outside Git.
