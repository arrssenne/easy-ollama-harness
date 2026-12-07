"""Outils de sécurité fichiers (validation de noms, chemins sûrs, sauvegardes horodatées)."""

from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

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
