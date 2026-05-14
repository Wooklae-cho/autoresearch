from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
from typing import Iterable


SOURCE_ROOT = Path(".claude")
OUTPUT_ROOT = Path("codex")
COMMAND_DIR = Path("commands") / "autoresearch"
SKILL_DIR = Path("skills") / "autoresearch"
REWRITE_NOTICE = (
    "**INTERACTION:** If structured user-input tooling is unavailable in the "
    "current Codex mode, ask the user directly in plain text and continue once "
    "the required context is available."
)
INVALID_MARKERS = (
    "AskUserQuestion",
    "ToolSearch",
    ".claude/",
    "~/.claude",
    "$HOME/.claude",
    "/loop ",
)
TOOL_AVAILABILITY_PATTERN = re.compile(
    r"\*\*TOOL AVAILABILITY:\*\*.*?(?=\n\n(?:\*\*|##|###|[A-Z][^\n]*:))",
    re.DOTALL,
)
ASK_PATTERNS = (
    (r"Ask via `AskUserQuestion`", "Ask the user directly"),
    (r"ask via `AskUserQuestion`", "ask the user directly"),
    (r"use `AskUserQuestion`", "ask the user directly"),
    (r"use AskUserQuestion", "ask the user directly"),
    (r"call `AskUserQuestion`", "ask the user directly"),
    (r"call AskUserQuestion", "ask the user directly"),
    (r"single AskUserQuestion call", "single grouped prompt"),
    (r"single `AskUserQuestion` call", "single grouped prompt"),
    (r"SINGLE `AskUserQuestion` call", "single grouped prompt"),
    (r"`AskUserQuestion` response", "direct response"),
    (r"AskUserQuestion:", "Direct prompt:"),
)
TEXT_REPLACEMENTS = (
    (".claude/skills/autoresearch", ".codex/skills/autoresearch"),
    (".claude/commands/autoresearch.md", ".codex/commands/autoresearch.md"),
    (".claude/commands/autoresearch", ".codex/commands/autoresearch"),
    ("~/.claude/", "~/.codex/"),
    ("$HOME/.claude/", "$HOME/.codex/"),
    (
        "## Phase 4: Generate — Spawn docs-manager Agent",
        "## Phase 4: Generate — Work In The Current Session",
    ),
    (
        "**CRITICAL:** Spawn `docs-manager` agent via Task tool with all "
        "gathered context. Do not wait for user input.",
        "**CRITICAL:** Generate or update the docs in the current Codex "
        "session using all gathered context. Do not wait for additional user "
        "input unless required context is missing.",
    ),
    ("### docs-manager Prompt Template", "### Generation Prompt Template"),
    ("### Multi-Agent Attack Collaboration", "### Iterative Attack Chaining"),
)


@dataclass(slots=True)
class ValidationReport:
    checked_files: list[Path]
    errors: list[str]
    warnings: list[str]


def repo_root_from_script(script_file: str | Path) -> Path:
    return Path(script_file).resolve().parent.parent


def build_source_to_target_map(
    repo_root: Path,
    output_root: Path | None = None,
) -> list[tuple[Path, Path]]:
    repo_root = Path(repo_root).resolve()
    output_root = (
        Path(output_root).resolve()
        if output_root is not None
        else (repo_root / OUTPUT_ROOT).resolve()
    )
    source_root = repo_root / SOURCE_ROOT

    mappings = [
        (
            source_root / "commands" / "autoresearch.md",
            output_root / "commands" / "autoresearch.md",
        ),
        (
            source_root / "skills" / "autoresearch" / "SKILL.md",
            output_root / "skills" / "autoresearch" / "SKILL.md",
        ),
    ]

    command_dir = source_root / "commands" / "autoresearch"
    for source_path in sorted(command_dir.glob("*.md")):
        mappings.append(
            (source_path, output_root / "commands" / "autoresearch" / source_path.name)
        )

    reference_dir = source_root / "skills" / "autoresearch" / "references"
    for source_path in sorted(reference_dir.glob("*.md")):
        mappings.append(
            (
                source_path,
                output_root / "skills" / "autoresearch" / "references" / source_path.name,
            )
        )

    return mappings


def generate_codex_assets(
    repo_root: Path,
    output_root: Path | None = None,
) -> list[Path]:
    repo_root = Path(repo_root).resolve()
    output_root = (
        Path(output_root).resolve()
        if output_root is not None
        else (repo_root / OUTPUT_ROOT).resolve()
    )

    command_root = output_root / "commands"
    skill_root = output_root / "skills"
    if command_root.exists():
        shutil.rmtree(command_root)
    if skill_root.exists():
        shutil.rmtree(skill_root)

    written_files: list[Path] = []
    for source_path, target_path in build_source_to_target_map(repo_root, output_root):
        text = source_path.read_text(encoding="utf-8")
        transformed = transform_text(text)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(transformed, encoding="utf-8")
        written_files.append(target_path)

    return written_files


def validate_codex_assets(
    repo_root: Path,
    output_root: Path | None = None,
) -> ValidationReport:
    repo_root = Path(repo_root).resolve()
    output_root = (
        Path(output_root).resolve()
        if output_root is not None
        else (repo_root / OUTPUT_ROOT).resolve()
    )

    checked_files: list[Path] = []
    errors: list[str] = []
    warnings: list[str] = []

    mappings = build_source_to_target_map(repo_root, output_root)
    expected_targets = {target.resolve() for _, target in mappings}

    for source_path, target_path in mappings:
        if not source_path.exists():
            errors.append(f"Missing source file: {source_path}")
            continue
        if not target_path.exists():
            errors.append(f"Missing generated file: {target_path}")
            continue

        checked_files.append(target_path)
        content = target_path.read_text(encoding="utf-8")
        for marker in INVALID_MARKERS:
            if marker in content:
                errors.append(f"{target_path}: found invalid marker {marker!r}")

    if output_root.exists():
        actual_targets = {
            path.resolve()
            for path in output_root.rglob("*")
            if path.is_file()
        }
        extras = sorted(actual_targets - expected_targets)
        for extra in extras:
            errors.append(f"Unexpected generated file: {extra}")
    else:
        errors.append(f"Generated output root does not exist: {output_root}")

    if not checked_files and not errors:
        warnings.append("No generated files were checked.")

    return ValidationReport(
        checked_files=checked_files,
        errors=errors,
        warnings=warnings,
    )


def install_codex_assets(
    output_root: Path,
    codex_home: Path,
    *,
    mode: str = "copy",
) -> list[Path]:
    output_root = Path(output_root).resolve()
    codex_home = Path(codex_home).expanduser().resolve()

    if mode not in {"copy", "symlink"}:
        raise ValueError(f"Unsupported install mode: {mode}")
    if not output_root.exists():
        raise FileNotFoundError(f"Generated Codex assets not found: {output_root}")

    installed_paths: list[Path] = []
    managed_targets = (
        Path("commands") / "autoresearch.md",
        Path("commands") / "autoresearch",
        Path("skills") / "autoresearch",
    )

    for relative_path in managed_targets:
        source_path = output_root / relative_path
        if not source_path.exists():
            raise FileNotFoundError(f"Missing generated asset: {source_path}")

        target_path = codex_home / relative_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        _remove_existing_path(target_path)

        if mode == "copy":
            if source_path.is_dir():
                shutil.copytree(source_path, target_path)
            else:
                shutil.copy2(source_path, target_path)
        else:
            try:
                target_path.symlink_to(source_path, target_is_directory=source_path.is_dir())
            except OSError as exc:
                raise RuntimeError(
                    "Symlink install failed. Enable developer mode or rerun with "
                    "--mode copy."
                ) from exc

        installed_paths.append(target_path)

    return installed_paths


def transform_text(text: str) -> str:
    transformed = text
    for old, new in TEXT_REPLACEMENTS:
        transformed = transformed.replace(old, new)

    transformed = TOOL_AVAILABILITY_PATTERN.sub(REWRITE_NOTICE, transformed)

    for pattern, replacement in ASK_PATTERNS:
        transformed = re.sub(pattern, replacement, transformed)

    transformed = transformed.replace("`AskUserQuestion`", "direct user prompts")
    transformed = transformed.replace("AskUserQuestion", "direct prompts")
    transformed = transformed.replace("ToolSearch", "normal repository and tool discovery")

    return transformed


def _remove_existing_path(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
        return
    path.unlink()

