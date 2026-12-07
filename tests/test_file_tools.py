"""Tests de sécurité des chemins et des sauvegardes horodatées."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.file_tools import (
    backup_file,
    commit_project_write,
    list_project_backups,
    list_project_files,
    preview_project_write,
    read_project_file,
    resolve_safe_path,
    validate_project_name,
)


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


def test_project_file_preview_commit_read_and_backups(tmp_path: Path) -> None:
    proj_dir = tmp_path / "MonProjet"
    (proj_dir / "files").mkdir(parents=True)
    (proj_dir / ".backups").mkdir(parents=True)

    # Aperçu création (ne doit rien écrire sur disque)
    p1 = preview_project_write(proj_dir, "notes/intro.md", "# Titre\nLigne 1\n")
    assert p1["exists"] is False
    assert p1["will_backup"] is False
    assert p1["lines_added"] == 2
    assert not (proj_dir / "files" / "notes" / "intro.md").exists()

    # Écriture réelle (création sans backup)
    c1 = commit_project_write(proj_dir, "notes/intro.md", "# Titre\nLigne 1\n")
    assert c1["written"] is True
    assert c1["backup_path"] is None

    # Lecture sécurisée
    r1 = read_project_file(proj_dir, "notes/intro.md")
    assert r1["content"] == "# Titre\nLigne 1\n"
    assert r1["line_count"] == 2

    # Aperçu modification
    p2 = preview_project_write(proj_dir, "notes/intro.md", "# Titre\nLigne 2\n")
    assert p2["exists"] is True
    assert p2["will_backup"] is True
    assert "-Ligne 1" in p2["diff"]
    assert "+Ligne 2" in p2["diff"]

    # Écriture modification -> crée backup dans .backups/
    c2 = commit_project_write(proj_dir, "notes/intro.md", "# Titre\nLigne 2\n")
    assert c2["backup_path"] is not None
    assert (proj_dir / ".backups" / c2["backup_path"]).is_file()
    assert (proj_dir / ".backups" / c2["backup_path"]).read_text(encoding="utf-8") == "# Titre\nLigne 1\n"

    files = list_project_files(proj_dir)
    backups = list_project_backups(proj_dir)
    assert [f["path"] for f in files] == ["notes/intro.md"]
    assert len(backups) == 1

    # Rejet chemins interdits et binaires
    with pytest.raises(ValueError):
        read_project_file(proj_dir, "../project.json")
    with pytest.raises(ValueError):
        preview_project_write(proj_dir, ".backups/evil.txt", "x")
    with pytest.raises(ValueError):
        commit_project_write(proj_dir, "project.json", "{}")

    bin_file = proj_dir / "files" / "image.bin"
    bin_file.write_bytes(b"\x00\x01\x02\xff")
    with pytest.raises(ValueError):
        read_project_file(proj_dir, "image.bin")
