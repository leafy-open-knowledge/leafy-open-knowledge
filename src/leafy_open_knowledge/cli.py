"""Command-line interface for botanical records and taxonomy datasets."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Sequence

from leafy_open_knowledge.explorer import serve as serve_explorer
from leafy_open_knowledge.coverage import (
    build_vernacular_coverage_report,
    write_vernacular_coverage_report,
)
from leafy_open_knowledge.taxonomy_db import TaxonomyDatabase
from leafy_open_knowledge.taxonomy_coverage import (
    build_vernacular_taxonomy_coverage_report,
    write_vernacular_taxonomy_coverage_report,
)
from leafy_open_knowledge.vernacular_index import build_vernacular_index, VernacularDatabase
from leafy_open_knowledge.validator import (
    validate_file,
    validate_taxon_corpus_file,
    validate_taxon_crosswalk_review_file,
    validate_vernacular_coverage_report_file,
    validate_vernacular_taxonomy_coverage_report_file,
    validate_vernacular_jsonl_file,
)
from leafy_open_knowledge.wfo import build_wfo_database, download_wfo_archive
from leafy_open_knowledge.wikidata import import_wikidata_vernacular_names
from leafy_open_knowledge.vascan import import_vascan_vernacular


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="leafy-ok",
        description="Validate botanical observations and work with traceable taxonomic data.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    observation = subparsers.add_parser("validate", help="validate a botanical observation JSON record")
    observation.add_argument("path", help="path to a botanical observation JSON record")

    taxa = subparsers.add_parser("validate-taxa", help="validate a small taxon reference corpus JSON file")
    taxa.add_argument("path", help="path to a taxon reference corpus JSON file")

    crosswalk_review = subparsers.add_parser(
        "validate-crosswalk-review",
        help="validate one source-versioned taxon crosswalk review JSON record",
    )
    crosswalk_review.add_argument("path", help="path to the taxon crosswalk review JSON file")

    vernacular = subparsers.add_parser(
        "validate-vernacular",
        help="validate a JSONL file of source-attributed vernacular-name assertions",
    )
    vernacular.add_argument("path", help="path to the vernacular-name JSONL file")

    vernacular_index = subparsers.add_parser(
        "vernacular-index",
        help="build and inspect a local searchable index of sourced vernacular names",
    )
    vernacular_index_actions = vernacular_index.add_subparsers(dest="vernacular_index_command", required=True)
    vernacular_index_build = vernacular_index_actions.add_parser("build", help="validate and build a SQLite search index")
    vernacular_index_build.add_argument("--input", required=True, help="validated JSONL or gzip JSONL source")
    vernacular_index_build.add_argument("--output", required=True, help="new SQLite index path; existing files are never overwritten")
    vernacular_index_build.add_argument("--batch-size", type=int, default=2000)
    vernacular_index_stats = vernacular_index_actions.add_parser("stats", help="show index counts and source metadata")
    vernacular_index_stats.add_argument("--database", required=True, help="SQLite vernacular search index")

    coverage = subparsers.add_parser(
        "coverage-vernacular",
        help="build a reproducible language, taxon and evidence coverage report from vernacular JSONL",
    )
    coverage.add_argument("path", help="path to the vernacular-name JSONL snapshot")
    coverage.add_argument("--output", help="optional JSON report output path")

    taxonomy_coverage = subparsers.add_parser(
        "coverage-taxonomy",
        help="measure vernacular assertion coverage by WFO family, rank and language",
    )
    taxonomy_coverage.add_argument("--database", required=True, help="pinned WFO SQLite database")
    taxonomy_coverage.add_argument("--vernacular", required=True, help="validated vernacular-name JSONL snapshot")
    taxonomy_coverage.add_argument("--manifest", required=True, help="matching v2 state or completed harvest report JSON")
    taxonomy_coverage.add_argument("--output", help="optional JSON report output path")

    coverage_validation = subparsers.add_parser(
        "validate-coverage",
        help="validate a machine-readable vernacular coverage report",
    )
    coverage_validation.add_argument("path", help="path to a vernacular coverage report JSON file")

    taxonomy_coverage_validation = subparsers.add_parser(
        "validate-taxonomy-coverage",
        help="validate a machine-readable taxonomy-aware vernacular coverage report",
    )
    taxonomy_coverage_validation.add_argument("path", help="path to a taxonomy-aware coverage report JSON file")

    vascan = subparsers.add_parser("vascan", help="import source-preserving VASCAN checklist data")
    vascan_actions = vascan.add_subparsers(dest="vascan_command", required=True)
    vascan_import = vascan_actions.add_parser(
        "import-vernacular",
        help="convert a checksum-pinned VASCAN Darwin Core Archive into validated vernacular JSONL",
    )
    vascan_import.add_argument("--archive", required=True, help="pinned VASCAN Darwin Core Archive ZIP")
    vascan_import.add_argument(
        "--manifest",
        default="data/sources/vascan-2026-08-04.json",
        help="source manifest with dataset identity, licence and expected checksum",
    )
    vascan_import.add_argument("--output", required=True, help="new JSONL output path; existing files are never overwritten")
    vascan_import.add_argument("--retrieved-at", help="optional ISO 8601 retrieval timestamp for reproducible builds")

    wikidata = subparsers.add_parser("wikidata", help="import multilingual Wikidata botanical names")
    wikidata_actions = wikidata.add_subparsers(dest="wikidata_command", required=True)
    wikidata_names = wikidata_actions.add_parser(
        "vernacular",
        help="fetch non-deprecated P1843 claims linked by exact WFO P7715 identifiers",
    )
    wikidata_names.add_argument("--database", required=True, help="built WFO SQLite database")
    wikidata_names.add_argument("--output", required=True, help="output JSONL path")
    wikidata_names.add_argument("--batch-size", type=int, default=500)
    wikidata_names.add_argument("--delay-seconds", type=float, default=2.0)
    wikidata_names.add_argument("--max-batches", type=int)
    wikidata_names.add_argument("--timeout", type=int, default=50)
    wikidata_names.add_argument("--overwrite", action="store_true")
    wikidata_names.add_argument("--resume", action="store_true")

    wfo = subparsers.add_parser("wfo", help="download, build and query the World Flora Online backbone")
    wfo_actions = wfo.add_subparsers(dest="wfo_command", required=True)

    fetch = wfo_actions.add_parser("fetch", help="download and checksum-verify the pinned WFO release")
    fetch.add_argument(
        "--cache-dir",
        default=str(Path.home() / ".cache" / "leafy-open-knowledge" / "wfo"),
        help="directory for the source archive and download manifest",
    )

    build = wfo_actions.add_parser("build", help="build a source-preserving SQLite database")
    build.add_argument("--archive", required=True, help="path to the verified WFO ColDP ZIP archive")
    build.add_argument("--output", required=True, help="output SQLite database path")

    stats = wfo_actions.add_parser("stats", help="show database record counts and source metadata")
    stats.add_argument("--database", required=True, help="path to the built SQLite database")

    search = wfo_actions.add_parser("search", help="search scientific-name prefixes")
    search.add_argument("--database", required=True, help="path to the built SQLite database")
    search.add_argument("--query", required=True, help="scientific-name prefix")
    search.add_argument("--limit", type=int, default=20)

    taxon = wfo_actions.add_parser("taxon", help="show one accepted taxonomic concept")
    taxon.add_argument("--database", required=True, help="path to the built SQLite database")
    taxon.add_argument("--id", required=True, dest="taxon_id", help="WFO taxon identifier")

    synonyms = wfo_actions.add_parser("synonyms", help="list synonym usages for an accepted taxon")
    synonyms.add_argument("--database", required=True, help="path to the built SQLite database")
    synonyms.add_argument("--taxon-id", required=True)
    synonyms.add_argument("--limit", type=int, default=500)

    path = wfo_actions.add_parser("path", help="show the source parent chain for an accepted taxon")
    path.add_argument("--database", required=True, help="path to the built SQLite database")
    path.add_argument("--taxon-id", required=True)
    path.add_argument("--max-depth", type=int, default=128)

    explore = wfo_actions.add_parser("explore", help="open a local read-only botanical web explorer")
    explore.add_argument("--database", required=True, help="path to the built WFO SQLite database")
    explore.add_argument("--vernacular-database", help="optional SQLite index built with 'vernacular-index build'")
    explore.add_argument("--host", default="127.0.0.1", help="loopback address only (default: 127.0.0.1)")
    explore.add_argument("--port", type=int, default=8765, help="local web port (default: 8765)")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate":
        errors = validate_file(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.path}")
        return 0

    if args.command == "validate-taxa":
        errors = validate_taxon_corpus_file(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.path}")
        return 0

    if args.command == "validate-crosswalk-review":
        errors = validate_taxon_crosswalk_review_file(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.path}")
        return 0

    if args.command == "validate-vernacular":
        errors = validate_vernacular_jsonl_file(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.path}")
        return 0

    if args.command == "vernacular-index":
        if args.vernacular_index_command == "build":
            try:
                _print_json(build_vernacular_index(args.input, args.output, batch_size=args.batch_size))
            except (OSError, ValueError, RuntimeError) as error:
                print(f"ERROR: {error}", file=sys.stderr)
                return 1
            return 0
        if args.vernacular_index_command == "stats":
            try:
                with VernacularDatabase(args.database) as database:
                    _print_json({"counts": database.counts(), "metadata": database.metadata()})
            except (OSError, ValueError) as error:
                print(f"ERROR: {error}", file=sys.stderr)
                return 1
            return 0

    if args.command == "validate-coverage":
        errors = validate_vernacular_coverage_report_file(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.path}")
        return 0

    if args.command == "validate-taxonomy-coverage":
        errors = validate_vernacular_taxonomy_coverage_report_file(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.path}")
        return 0

    if args.command == "coverage-vernacular":
        try:
            report = build_vernacular_coverage_report(args.path)
            if args.output:
                output_path = write_vernacular_coverage_report(report, args.output)
                print(f"WRITTEN: {output_path}")
            else:
                _print_json(report)
        except (OSError, ValueError) as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
        return 0

    if args.command == "coverage-taxonomy":
        try:
            report = build_vernacular_taxonomy_coverage_report(
                args.vernacular,
                args.database,
                manifest_path=args.manifest,
            )
            if args.output:
                output_path = write_vernacular_taxonomy_coverage_report(report, args.output)
                print(f"WRITTEN: {output_path}")
            else:
                _print_json(report)
        except (OSError, ValueError) as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
        return 0

    if args.command == "vascan" and args.vascan_command == "import-vernacular":
        try:
            report = import_vascan_vernacular(
                args.archive,
                args.manifest,
                args.output,
                retrieved_at=args.retrieved_at,
            )
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
        _print_json(report)
        return 0

    if args.command == "wikidata" and args.wikidata_command == "vernacular":
        report = import_wikidata_vernacular_names(
            args.database,
            args.output,
            batch_size=args.batch_size,
            delay_seconds=args.delay_seconds,
            max_batches=args.max_batches,
            timeout=args.timeout,
            overwrite=args.overwrite,
            resume=args.resume,
        )
        _print_json(report)
        return 0

    if args.wfo_command == "fetch":
        archive = download_wfo_archive(Path(args.cache_dir).expanduser())
        _print_json({"archive": str(archive), "status": "verified"})
        return 0

    if args.wfo_command == "build":
        report = build_wfo_database(args.archive, args.output)
        _print_json(report)
        return 0

    if args.wfo_command == "explore":
        try:
            serve_explorer(
                args.database,
                host=args.host,
                port=args.port,
                vernacular_database_path=args.vernacular_database,
            )
        except (OSError, ValueError) as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
        return 0

    with TaxonomyDatabase(args.database) as database:
        if args.wfo_command == "stats":
            _print_json({"counts": database.counts(), "metadata": database.metadata()})
            return 0
        if args.wfo_command == "search":
            _print_json(database.search_names(args.query, args.limit))
            return 0
        if args.wfo_command == "taxon":
            result = database.get_taxon(args.taxon_id)
            if result is None:
                print(f"NOT FOUND: {args.taxon_id}", file=sys.stderr)
                return 1
            _print_json(result)
            return 0
        if args.wfo_command == "synonyms":
            _print_json(database.get_synonyms(args.taxon_id, args.limit))
            return 0
        if args.wfo_command == "path":
            _print_json(database.get_taxonomy_path(args.taxon_id, args.max_depth))
            return 0

    parser.error("Unknown WFO command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
