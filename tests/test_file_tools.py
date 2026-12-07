"""Tests de sécurité des chemins et des sauvegardes horodatées."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.file_tools import backup_file, resolve_safe_path, validate_project_name


@pytest.mark.parametrize(
    "raw_name,expected",
    [
        ("mon_projet", "mon_projet"),
        ("  Krea-Test 01  ", "Krea-Test 01"),
        ("Projet.v2", "Projet.v2"),
    ],
)
def test_validate_project_name_accepts_safe_names(raw_name: str, expected: str) -> None:
    assert validate_project_name(raw_name) == expected


@pytest.mark.parametrize(
    "bad_name",
    ["", "   ", "..", "../hack", "a/b", "a\\b", "CON", "nul", "bad.", "bad:name"],
)
def test_validate_project_name_rejects_unsafe_names(bad_name: str) -> None:
    with pytest.raises(ValueError):
        validate_project_name(bad_name)


def test_resolve_safe_path_blocks_traversal_and_prefix_trap(tmp_path: Path) -> None:
    files_dir = tmp_path / "files"
    files_dir.mkdir()
    evil_sibling = tmp_path / "files_evil"
    evil_sibling.mkdir()

    safe = resolve_safe_path(files_dir, "notes/test.md")
    assert safe == (files_dir / "notes" / "test.md").resolve()

    with pytest.raises(ValueError):
        resolve_safe_path(files_dir, "../files_evil/secret.txt")

    with pytest.raises(ValueError):
        resolve_safe_path(files_dir, "C:/Windows/System32/drivers/etc/hosts")

    with pytest.raises(ValueError):
        resolve_safe_path(files_dir, "sub/CON.txt")


def test_backup_file_creates_timestamped_non_overwriting_copies(tmp_path: Path) -> None:
    files_dir = tmp_path / "files"
    backups_dir = tmp_path / ".backups"
    target = files_dir / "sub" / "script.py"
    target.parent.mkdir(parents=True)
    target.write_text("print('v1')\n", encoding="utf-8")

    b1 = backup_file(target, backups_dir, files_dir, timestamp="20261207-105000")
    assert b1 is not None and b1.exists()
    assert b1.read_text(encoding="utf-8") == "print('v1')\n"

    target.write_text("print('v2')\n", encoding="utf-8")
    b2 = backup_file(target, backups_dir, files_dir, timestamp="20261207-105000")
    assert b2 is not None and b2.exists()
    assert b2 != b1
    assert b1.read_text(encoding="utf-8") == "print('v1')\n"
    assert b2.read_text(encoding="utf-8") == "print('v2')\n"
