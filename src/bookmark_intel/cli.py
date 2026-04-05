"""CLI entrypoints for bookmark analysis."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from .pipeline import run_analysis
from .taxonomy import load_taxonomy


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bookmark-intel",
        description="Analyze Brave bookmarks and group them by topic.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser(
        "analyze",
        help="Run bookmark analysis and generate CSV/JSON/Markdown outputs.",
    )
    analyze.add_argument(
        "--bookmarks-file",
        required=True,
        type=Path,
        help="Path to Brave Bookmarks JSON file.",
    )
    analyze.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory. Defaults to ./outputs/<timestamp>",
    )
    analyze.add_argument(
        "--taxonomy-file",
        type=Path,
        default=None,
        help="Optional custom taxonomy JSON file.",
    )
    analyze.add_argument(
        "--logseq-dir",
        type=Path,
        default=None,
        help="Optional Logseq root directory to enrich overlap context.",
    )
    analyze.add_argument(
        "--keep-duplicates",
        action="store_true",
        help="Keep duplicate URLs instead of collapsing to latest entry.",
    )
    analyze.add_argument(
        "--low-confidence-threshold",
        type=float,
        default=0.52,
        help="Confidence threshold for low_confidence_review.csv.",
    )

    scaffold = subparsers.add_parser(
        "scaffold-taxonomy",
        help="Write the default taxonomy JSON to a custom path for editing.",
    )
    scaffold.add_argument(
        "--output-file",
        type=Path,
        required=True,
        help="Where to write the editable taxonomy JSON file.",
    )

    return parser


def _resolve_output_dir(raw_output: Path | None) -> Path:
    if raw_output:
        return raw_output
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    return Path("outputs") / stamp


def _cmd_analyze(args: argparse.Namespace) -> int:
    output_dir = _resolve_output_dir(args.output_dir)
    result = run_analysis(
        bookmarks_file=args.bookmarks_file,
        output_dir=output_dir,
        taxonomy_file=args.taxonomy_file,
        logseq_dir=args.logseq_dir,
        keep_duplicates=args.keep_duplicates,
        low_confidence_threshold=args.low_confidence_threshold,
    )
    print(json.dumps(result.to_dict(), indent=2))
    return 0


def _cmd_scaffold_taxonomy(args: argparse.Namespace) -> int:
    output_file: Path = args.output_file
    output_file.parent.mkdir(parents=True, exist_ok=True)
    taxonomy = load_taxonomy()
    output_file.write_text(json.dumps(taxonomy.raw, indent=2), encoding="utf-8")
    print(f"Wrote taxonomy scaffold to {output_file}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "analyze":
        return _cmd_analyze(args)
    if args.command == "scaffold-taxonomy":
        return _cmd_scaffold_taxonomy(args)
    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
