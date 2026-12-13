# Data principles

## 1. Observation is not diagnosis

An observation records what a person or instrument directly perceived or measured. An interpretation explains what an observation may mean. A hypothesis is a possible explanation that still needs evidence.

Do not encode an inferred cause as if it were directly observed.

## 2. Provenance travels with the record

Record who or what created the record, when it was recorded, and the source type. Add method notes, source references, and license details when known. Do not invent missing provenance.

## 3. Context matters

Plant part, life stage, cultivation setting, environment, and observation method can change how a record should be interpreted. Unknown values should remain unknown.

## 4. Uncertainty is explicit

The uncertainty object describes the state of the evidence, not the probability that a diagnosis is true. The labels in this first schema are qualitative workflow markers, not calibrated statistical confidence.

Use `insufficient_evidence` when the record does not support a reliable conclusion. List missing information where useful.

## 5. Evidence must be traceable

Evidence entries describe the kind of supporting material and may include a URI, media type, checksum, source identifier, and license. A URI alone does not prove that content is accessible, authentic, or correctly attributed.

## 6. Privacy and location

Do not publish personal information. Prefer locality or region over exact coordinates. Only include exact coordinates when lawful, necessary, and safe for the subject and contributor.

## 7. Examples are not scientific claims

Repository examples are fictional illustrations of the data model. They must not be reused as real observations or presented as validated botanical guidance.
