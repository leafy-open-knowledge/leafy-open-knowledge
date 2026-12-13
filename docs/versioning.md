# Schema versioning

The schema uses semantic versioning independently of the Python package.

- **Patch**: clarify descriptions or fix constraints without changing accepted data.
- **Minor**: add backward-compatible optional properties or enum values.
- **Major**: remove or rename properties, change required fields, or otherwise break compatibility.

Every schema release must include:
1. A versioned schema file.
2. Valid and invalid example records.
3. Tests for intended compatibility changes.
4. A migration note for breaking changes.
5. A changelog entry.

The current schema is `1.0.0`. It is an initial public draft, not a ratified community standard. Changes should be discussed in an issue before implementation.
