"""Command-line interface."""

from __future__ import annotations

import argparse
import sys

from leafy_open_knowledge.validator import validate_file, validate_taxon_corpus_file


def main() -> int:
    parser = argparse.ArgumentParser(prog="leafy-ok", description="Validate Leafy Open Knowledge records.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    observation_parser = subparsers.add_parser("validate", help="validate a botanical observation JSON record")
    observation_parser.add_argument("path", help="path to a botanical observation JSON record")

    taxa_parser = subparsers.add_parser("validate-taxa", help="validate a taxon reference corpus JSON file")
    taxa_parser.add_argument("path", help="path to a taxon reference corpus JSON file")

    args = parser.parse_args()
    errors = (
        validate_taxon_corpus_file(args.path)
        if args.command == "validate-taxa"
        else validate_file(args.path)
    )
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"VALID: {args.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
