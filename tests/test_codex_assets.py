from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from scripts.codex_assets import (
    build_source_to_target_map,
    generate_codex_assets,
    install_codex_assets,
    validate_codex_assets,
)


class CodexAssetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_root = Path(__file__).resolve().parents[1]

    def test_sync_creates_expected_files_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_root = Path(temp_dir) / "codex"
            written_files = generate_codex_assets(self.repo_root, output_root)
            report = validate_codex_assets(self.repo_root, output_root)

            self.assertEqual(report.errors, [])
            self.assertGreater(len(written_files), 0)
            self.assertEqual(len(written_files), len(report.checked_files))

            command_root = output_root / "commands" / "autoresearch.md"
            self.assertIn(".codex/skills/autoresearch", command_root.read_text(encoding="utf-8"))

    def test_validator_rejects_claude_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_root = Path(temp_dir) / "codex"
            generate_codex_assets(self.repo_root, output_root)
            target = output_root / "commands" / "autoresearch.md"
            target.write_text(
                target.read_text(encoding="utf-8") + "\nAskUserQuestion\n",
                encoding="utf-8",
            )

            report = validate_codex_assets(self.repo_root, output_root)
            self.assertTrue(any("AskUserQuestion" in error for error in report.errors))

    def test_copy_install_places_expected_targets(self) -> None:
        with tempfile.TemporaryDirectory() as output_dir, tempfile.TemporaryDirectory() as home_dir:
            output_root = Path(output_dir) / "codex"
            codex_home = Path(home_dir) / ".codex"
            generate_codex_assets(self.repo_root, output_root)

            installed = install_codex_assets(output_root, codex_home, mode="copy")
            self.assertEqual(len(installed), 3)

            expected = [
                codex_home / "commands" / "autoresearch.md",
                codex_home / "commands" / "autoresearch",
                codex_home / "skills" / "autoresearch",
            ]
            for path in expected:
                self.assertTrue(path.exists())

    def test_symlink_install_places_expected_targets(self) -> None:
        with tempfile.TemporaryDirectory() as output_dir, tempfile.TemporaryDirectory() as home_dir:
            output_root = Path(output_dir) / "codex"
            codex_home = Path(home_dir) / ".codex"
            generate_codex_assets(self.repo_root, output_root)

            if not _symlink_supported(Path(home_dir)):
                self.skipTest("Symlinks are not available in this environment.")

            installed = install_codex_assets(output_root, codex_home, mode="symlink")
            self.assertEqual(len(installed), 3)
            for path in installed:
                self.assertTrue(path.is_symlink())

    def test_generated_tree_has_no_missing_or_extra_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_root = Path(temp_dir) / "codex"
            generate_codex_assets(self.repo_root, output_root)

            expected_targets = {
                target.resolve()
                for _, target in build_source_to_target_map(self.repo_root, output_root)
            }
            actual_targets = {
                path.resolve()
                for path in output_root.rglob("*")
                if path.is_file()
            }

            self.assertEqual(actual_targets, expected_targets)


def _symlink_supported(base_dir: Path) -> bool:
    source = base_dir / "source"
    target = base_dir / "target"
    source.mkdir(exist_ok=True)
    try:
        target.symlink_to(source, target_is_directory=True)
    except OSError:
        return False
    finally:
        if target.exists() or target.is_symlink():
            target.unlink()
        source.rmdir()
    return True


if __name__ == "__main__":
    unittest.main()
