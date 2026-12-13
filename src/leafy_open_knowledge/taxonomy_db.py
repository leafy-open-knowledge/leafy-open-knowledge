"""Read-only query helpers for a built Leafy Open Knowledge taxonomy database."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from leafy_open_knowledge.wfo import normalize_scientific_name


class TaxonomyDatabase:
    """Small read-only interface over the source-preserving SQLite taxonomy database."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        uri = self.path.resolve().as_uri() + "?mode=ro"
        self._connection = sqlite3.connect(uri, uri=True)
        self._connection.row_factory = sqlite3.Row
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version != 1:
            self._connection.close()
            raise ValueError(f"Unsupported taxonomy database schema version: {version}")

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "TaxonomyDatabase":
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

    def metadata(self) -> dict[str, Any]:
        """Return source and build metadata, decoding JSON-valued fields."""
        result: dict[str, Any] = {}
        for row in self._connection.execute("SELECT key, value FROM dataset_metadata ORDER BY key"):
            try:
                result[row["key"]] = json.loads(row["value"])
            except (TypeError, json.JSONDecodeError):
                result[row["key"]] = row["value"]
        return result

    def counts(self) -> dict[str, int]:
        """Return source record counts without conflating names, taxa and synonyms."""
        tables = ("names", "taxa", "synonyms", "bibliographic_references", "type_material")
        return {
            table: self._connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in tables
        }

    def search_names(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        """Search a case-insensitive scientific-name prefix, preserving source relations."""
        normalized = normalize_scientific_name(query)
        if not normalized:
            raise ValueError("Search query must contain at least one non-whitespace character")
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")
        rows = self._connection.execute(
            """
            SELECT name_id, scientific_name, authorship, rank, relation_status, taxon_id
            FROM (
                SELECT n.id AS name_id, n.scientific_name, n.authorship, n.rank,
                       'accepted' AS relation_status, t.id AS taxon_id
                FROM names n JOIN taxa t ON t.name_id = n.id
                WHERE n.scientific_name_key LIKE ?
                UNION ALL
                SELECT n.id, n.scientific_name, n.authorship, n.rank,
                       'synonym', s.taxon_id
                FROM names n JOIN synonyms s ON s.name_id = n.id
                WHERE n.scientific_name_key LIKE ?
                UNION ALL
                SELECT n.id, n.scientific_name, n.authorship, n.rank,
                       'unlinked', NULL
                FROM names n
                WHERE n.scientific_name_key LIKE ?
                  AND NOT EXISTS (SELECT 1 FROM taxa t WHERE t.name_id = n.id)
                  AND NOT EXISTS (SELECT 1 FROM synonyms s WHERE s.name_id = n.id)
            )
            ORDER BY CASE relation_status WHEN 'accepted' THEN 0
                                          WHEN 'synonym' THEN 1 ELSE 2 END,
                     scientific_name
            LIMIT ?
            """,
            (normalized + "%", normalized + "%", normalized + "%", limit),
        )
        return [dict(row) for row in rows]

    def get_taxon(self, taxon_id: str) -> dict[str, Any] | None:
        """Return one accepted taxonomic concept and its source-provided name."""
        row = self._connection.execute(
            "SELECT * FROM accepted_taxa WHERE taxon_id = ?",
            (taxon_id,),
        ).fetchone()
        return dict(row) if row else None

    def get_synonyms(self, taxon_id: str, limit: int = 500) -> list[dict[str, Any]]:
        """Return source-listed synonym usages for an accepted taxon."""
        if not 1 <= limit <= 10_000:
            raise ValueError("Limit must be between 1 and 10000")
        rows = self._connection.execute(
            """
            SELECT synonym_usage_id, taxon_id, name_id, scientific_name,
                   authorship, rank, according_to_id, reference_id,
                   name_link, synonym_link
            FROM synonym_usages
            WHERE taxon_id = ?
            ORDER BY scientific_name
            LIMIT ?
            """,
            (taxon_id, limit),
        )
        return [dict(row) for row in rows]

    def get_taxonomy_path(self, taxon_id: str, max_depth: int = 128) -> list[dict[str, Any]]:
        """Return the source parent chain from highest available ancestor to target."""
        if not 1 <= max_depth <= 512:
            raise ValueError("max_depth must be between 1 and 512")
        rows = self._connection.execute(
            """
            WITH RECURSIVE ancestors(id, name_id, parent_id, depth, visited) AS (
                SELECT id, name_id, parent_id, 0, '|' || id || '|'
                FROM taxa WHERE id = ?
                UNION ALL
                SELECT parent.id, parent.name_id, parent.parent_id,
                       child.depth + 1, child.visited || parent.id || '|'
                FROM taxa parent
                JOIN ancestors child ON parent.id = child.parent_id
                WHERE child.depth < ?
                  AND instr(child.visited, '|' || parent.id || '|') = 0
            )
            SELECT a.id AS taxon_id, a.parent_id, n.scientific_name,
                   n.authorship, n.rank, a.depth
            FROM ancestors a JOIN names n ON n.id = a.name_id
            ORDER BY a.depth DESC
            """,
            (taxon_id, max_depth),
        )
        return [dict(row) for row in rows]
