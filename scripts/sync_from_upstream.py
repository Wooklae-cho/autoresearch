from __future__ import annotations

import argparse
from pathlib import Path
import sys

from codex_assets import generate_codex_assets, repo_root_from_script


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate Codex assets from the upstream .claude source tree.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=repo_root_from_script(__file__),
        help="Repository root containing the .claude source tree.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Destination directory for generated Codex assets (default: <repo>/codex).",
    )
    args = parser.parse_args()

    written_files = generate_codex_assets(args.repo_root, args.output_root)
    output_root = (
        args.output_root.resolve()
        if args.output_root is not None
        else args.repo_root.resolve() / "codex"
    )
    print(f"Generated {len(written_files)} files in {output_root}")
    for path in written_files:
        print(f" - {path.relative_to(output_root.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
