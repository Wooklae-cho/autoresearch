from __future__ import annotations

import argparse
from pathlib import Path
import sys

from codex_assets import repo_root_from_script, validate_codex_assets


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate generated Codex assets for parity and banned tokens.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=repo_root_from_script(__file__),
        help="Repository root containing .claude and codex trees.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Generated Codex asset root to validate (default: <repo>/codex).",
    )
    args = parser.parse_args()

    report = validate_codex_assets(args.repo_root, args.output_root)
    output_root = (
        args.output_root.resolve()
        if args.output_root is not None
        else args.repo_root.resolve() / "codex"
    )
    for warning in report.warnings:
        print(f"WARNING: {warning}")
    if report.errors:
        for error in report.errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Validated {len(report.checked_files)} generated files in {output_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
