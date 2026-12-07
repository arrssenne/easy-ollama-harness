"""Outils de sécurité fichiers (validation de noms, chemins sûrs, sauvegardes horodatées)."""

from __future__ import annotations

import difflib
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FORBIDDEN_FILE_SEGMENTS = {".backups", "project.json", ".git"}
MAX_TEXT_FILE_BYTES = 512_000

WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

PROJECT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,79}$")


def validate_project_name(name: str) -> str:
    """Valide un nom de projet destiné à devenir un sous-dossier de workspace_root."""
    if not isinstance(name, str):
        raise ValueError("Le nom du projet doit être une chaîne de caractères.")
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("Le nom du projet ne peut pas être vide.")
    if cleaned in {".", ".."} or ".." in cleaned or "/" in cleaned or "\\" in cleaned:
        raise ValueError("Le nom du projet contient une séquence de chemin interdite.")
    if cleaned.endswith(".") or cleaned.endswith(" "):
        raise ValueError("Le nom du projet ne peut pas se terminer par un point ou un espace.")
    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        raise ValueError(f"Le nom '{cleaned}' est réservé sous Windows.")
    if not PROJECT_NAME_PATTERN.match(cleaned):
        raise ValueError(
            "Le nom du projet ne doit contenir que lettres, chiffres, espaces, '.', '_' ou '-' (max 80 caractères)."
        )
    return cleaned


def resolve_safe_path(
    base_dir: Path,
    relative_path: str,
    forbidden_names: set[str] | None = None,
) -> Path:
    """Résout un chemin relatif à l'intérieur de base_dir en bloquant toute traversée."""
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Le chemin relatif ne peut pas être vide.")

    raw = relative_path.strip().replace("\\", "/")
    candidate_rel = Path(raw)
    if candidate_rel.is_absolute() or (len(raw) >= 2 and raw[1] == ":"):
        raise ValueError("Les chemins absolus sont interdits.")

    for part in candidate_rel.parts:
        if part in {"", ".", ".."}:
            raise ValueError("Traversée de chemin ('..') ou segment invalide interdit.")
        stem = part.split(".")[0].upper()
        if part.upper() in WINDOWS_RESERVED_NAMES or stem in WINDOWS_RESERVED_NAMES:
            raise ValueError(f"Segment de chemin réservé sous Windows : '{part}'.")
        if forbidden_names and part in forbidden_names:
            raise ValueError(f"Nom ou dossier interdit : '{part}'.")

    resolved_base = base_dir.resolve()
    resolved_target = (resolved_base / candidate_rel).resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise ValueError("Le chemin résolu sort du répertoire autorisé.")
    if resolved_target == resolved_base:
        raise ValueError("Le chemin cible doit désigner un fichier ou sous-chemin, pas la racine.")
    return resolved_target


def backup_file(
    target_file: Path,
    backups_dir: Path,
    base_dir: Path,
    timestamp: str | None = None,
) -> Path | None:
    """Crée une copie horodatée de target_file dans backups_dir avant écrasement."""
    if not target_file.exists():
        return None
    if not target_file.is_file():
        raise ValueError("La cible de sauvegarde doit être un fichier existant.")

    resolved_base = base_dir.resolve()
    resolved_target = target_file.resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise ValueError("La cible de sauvegarde sort du répertoire autorisé.")

    rel_path = resolved_target.relative_to(resolved_base)
    stamp = timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")

    backup_parent = backups_dir.resolve() / rel_path.parent
    backup_parent.mkdir(parents=True, exist_ok=True)

    backup_path = backup_parent / f"{rel_path.name}.{stamp}.bak"
    counter = 1
    while backup_path.exists():
        backup_path = backup_parent / f"{rel_path.name}.{stamp}_{counter}.bak"
        counter += 1

    shutil.copy2(resolved_target, backup_path)
    return backup_path


def _iso_mtime(stat_result: os.stat_result) -> str:
    return (
        datetime.fromtimestamp(stat_result.st_mtime, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def list_project_files(project_dir: Path) -> list[dict[str, Any]]:
    """Liste tous les fichiers dans <projet>/files/ triés par chemin relatif POSIX."""
    files_dir = (project_dir / "files").resolve()
    if not files_dir.is_dir():
        return []

    items: list[dict[str, Any]] = []
    for entry in files_dir.rglob("*"):
        if not entry.is_file():
            continue
        rel = entry.relative_to(files_dir).as_posix()
        st = entry.stat()
        items.append(
            {
                "path": rel,
                "size_bytes": st.st_size,
                "modified_at": _iso_mtime(st),
                "extension": entry.suffix.lower(),
            }
        )
    items.sort(key=lambda item: item["path"].lower())
    return items


def list_project_backups(project_dir: Path) -> list[dict[str, Any]]:
    """Liste les sauvegardes horodatées dans <projet>/.backups/, les plus récentes d'abord."""
    backups_dir = (project_dir / ".backups").resolve()
    if not backups_dir.is_dir():
        return []

    items: list[dict[str, Any]] = []
    for entry in backups_dir.rglob("*"):
        if not entry.is_file():
            continue
        rel = entry.relative_to(backups_dir).as_posix()
        st = entry.stat()
        items.append(
            {
                "path": rel,
                "size_bytes": st.st_size,
                "modified_at": _iso_mtime(st),
            }
        )
    items.sort(key=lambda item: (item["modified_at"], item["path"]), reverse=True)
    return items


def _read_utf8_file(target: Path, max_bytes: int) -> tuple[str, int]:
    """Lit un fichier texte UTF-8 en rejetant les binaires et fichiers trop volumineux."""
    raw = target.read_bytes()
    if len(raw) > max_bytes:
        raise ValueError(
            f"Le fichier dépasse la limite autorisée ({len(raw)} octets > {max_bytes} octets)."
        )
    if b"\x00" in raw:
        raise ValueError("Les fichiers binaires ne peuvent pas être lus comme texte.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Le fichier n'est pas encodé en UTF-8 valide.") from exc
    return text, len(raw)


def read_project_file(
    project_dir: Path,
    relative_path: str,
    max_bytes: int = MAX_TEXT_FILE_BYTES,
) -> dict[str, Any]:
    """Lit un fichier texte sécurisé à l'intérieur de <projet>/files/."""
    files_dir = (project_dir / "files").resolve()
    target = resolve_safe_path(
        files_dir, relative_path, forbidden_names=FORBIDDEN_FILE_SEGMENTS
    )
    if not target.exists():
        raise FileNotFoundError(f"Fichier '{relative_path}' introuvable dans files/.")
    if not target.is_file():
        raise ValueError(f"'{relative_path}' n'est pas un fichier.")

    content, size_bytes = _read_utf8_file(target, max_bytes=max_bytes)
    rel_posix = target.relative_to(files_dir).as_posix()
    return {
        "path": rel_posix,
        "content": content,
        "size_bytes": size_bytes,
        "line_count": len(content.splitlines()),
    }


def preview_project_write(
    project_dir: Path,
    relative_path: str,
    new_content: str,
) -> dict[str, Any]:
    """Valide le chemin et calcule l'aperçu + diff unifié sans rien écrire sur disque."""
    if not isinstance(new_content, str):
        raise ValueError("Le contenu du fichier doit être une chaîne de texte.")

    files_dir = (project_dir / "files").resolve()
    target = resolve_safe_path(
        files_dir, relative_path, forbidden_names=FORBIDDEN_FILE_SEGMENTS
    )
    rel_posix = target.relative_to(files_dir).as_posix()

    exists = target.exists()
    old_content = ""
    if exists:
        if not target.is_file():
            raise ValueError(f"'{rel_posix}' existe et n'est pas un fichier.")
        old_content, _ = _read_utf8_file(target, max_bytes=MAX_TEXT_FILE_BYTES)

    old_lines = old_content.splitlines()
    new_lines = new_content.splitlines()
    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{rel_posix}" if exists else "/dev/null",
            tofile=f"b/{rel_posix}",
            lineterm="",
        )
    )
    lines_added = sum(
        1 for line in diff_lines if line.startswith("+") and not line.startswith("+++")
    )
    lines_removed = sum(
        1 for line in diff_lines if line.startswith("-") and not line.startswith("---")
    )

    return {
        "path": rel_posix,
        "exists": exists,
        "old_content": old_content,
        "new_content": new_content,
        "diff": "\n".join(diff_lines),
        "will_backup": exists,
        "lines_added": lines_added,
        "lines_removed": lines_removed,
    }


def commit_project_write(
    project_dir: Path,
    relative_path: str,
    new_content: str,
) -> dict[str, Any]:
    """Sauvegarde l'ancienne version dans .backups/ puis écrit atomiquement dans files/."""
    if not isinstance(new_content, str):
        raise ValueError("Le contenu du fichier doit être une chaîne de texte.")

    encoded = new_content.encode("utf-8")
    if len(encoded) > MAX_TEXT_FILE_BYTES:
        raise ValueError(
            f"Le contenu dépasse la limite autorisée ({len(encoded)} octets > {MAX_TEXT_FILE_BYTES} octets)."
        )

    files_dir = (project_dir / "files").resolve()
    backups_dir = (project_dir / ".backups").resolve()
    target = resolve_safe_path(
        files_dir, relative_path, forbidden_names=FORBIDDEN_FILE_SEGMENTS
    )
    if target.exists() and not target.is_file():
        raise ValueError("La cible existe déjà et n'est pas un fichier.")

    backup_rel: str | None = None
    if target.exists():
        backup_path = backup_file(target, backups_dir, files_dir)
        if backup_path is not None:
            backup_rel = backup_path.relative_to(backups_dir).as_posix()

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=f".{target.name}.", suffix=".tmp"
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(encoded)
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    return {
        "written": True,
        "path": target.relative_to(files_dir).as_posix(),
        "size_bytes": len(encoded),
        "backup_path": backup_rel,
    }
