from __future__ import annotations

import argparse
from pathlib import Path
import sys

from codex_assets import install_codex_assets, repo_root_from_script


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install generated Codex assets into a CODEX_HOME directory.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=repo_root_from_script(__file__),
        help="Repository root containing the generated codex/ tree.",
    )
    parser.add_argument(
        "--source-root",
        type=Path,
        default=None,
        help="Generated Codex asset root to install (default: <repo>/codex).",
    )
    parser.add_argument(
        "--codex-home",
        type=Path,
        default=Path.home() / ".codex",
        help="Target CODEX_HOME directory (default: ~/.codex).",
    )
    parser.add_argument(
        "--mode",
        choices=("copy", "symlink"),
        default="copy",
        help="Install mode. copy is the default; symlink is useful for local development.",
    )
    args = parser.parse_args()

    source_root = (
        args.source_root.resolve()
        if args.source_root is not None
        else args.repo_root.resolve() / "codex"
    )
    installed = install_codex_assets(source_root, args.codex_home, mode=args.mode)
    print(f"Installed {len(installed)} targets into {args.codex_home.resolve()}")
    for path in installed:
        print(f" - {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
