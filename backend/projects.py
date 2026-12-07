"""Gestionnaire de projets locaux et persistance des conversations JSON (sans SQL)."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import atomic_write_json
from backend.file_tools import resolve_safe_path, validate_project_name

CHAT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
DEFAULT_CHAT_TITLE = "Nouvelle conversation"


def _utc_now_iso() -> str:
    """Retourne un horodatage UTC ISO-8601 sans microsecondes."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_chat_id(chat_id: str) -> str:
    """Valide un identifiant de conversation sûr pour un nom de fichier JSON."""
    if not isinstance(chat_id, str):
        raise ValueError("L'identifiant du chat doit être une chaîne de caractères.")
    cleaned = chat_id.strip()
    if not CHAT_ID_PATTERN.match(cleaned):
        raise ValueError(
            "Identifiant de chat invalide (lettres, chiffres, '_' et '-' uniquement, max 80 caractères)."
        )
    return cleaned


def _project_dir_and_subdirs(
    workspace_root: Path, project_name: str
) -> tuple[str, Path, Path, Path, Path]:
    """Résout le dossier du projet et ses sous-dossiers standards de manière sécurisée."""
    clean_name = validate_project_name(project_name)
    resolved_ws = workspace_root.resolve()
    project_dir = resolve_safe_path(resolved_ws, clean_name)
    return (
        clean_name,
        project_dir,
        project_dir / "chats",
        project_dir / "files",
        project_dir / ".backups",
    )


def _count_project_items(chats_dir: Path, files_dir: Path) -> tuple[int, int]:
    """Compte les conversations JSON et les fichiers non cachés du projet."""
    chat_count = (
        sum(1 for p in chats_dir.iterdir() if p.is_file() and p.suffix.lower() == ".json")
        if chats_dir.is_dir()
        else 0
    )
    file_count = (
        sum(1 for p in files_dir.rglob("*") if p.is_file())
        if files_dir.is_dir()
        else 0
    )
    return chat_count, file_count


def _read_project_json(project_dir: Path, fallback_name: str) -> dict[str, Any]:
    """Lit project.json ou synthétise les métadonnées par défaut si absent."""
    meta_path = project_dir / "project.json"
    if meta_path.is_file():
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"project.json invalide dans '{fallback_name}' : {exc}") from exc
        if not isinstance(raw, dict):
            raise ValueError(f"project.json invalide dans '{fallback_name}'.")
    else:
        raw = {}

    now = _utc_now_iso()
    return {
        "name": str(raw.get("name") or fallback_name),
        "description": str(raw.get("description") or ""),
        "system_prompt": str(raw.get("system_prompt") or ""),
        "default_model": str(raw.get("default_model") or ""),
        "created_at": str(raw.get("created_at") or now),
        "updated_at": str(raw.get("updated_at") or ""),
    }


def _touch_project_updated_at(project_dir: Path, name: str) -> None:
    """Met à jour le champ updated_at dans project.json lors d'une modification de chat."""
    meta_path = project_dir / "project.json"
    if not meta_path.is_file():
        return
    try:
        meta = _read_project_json(project_dir, name)
        meta["updated_at"] = _utc_now_iso()
        atomic_write_json(meta_path, meta)
    except ValueError:
        pass


def list_projects(workspace_root: Path) -> list[dict[str, Any]]:
    """Liste tous les projets du répertoire workspace_root."""
    resolved_ws = workspace_root.resolve()
    resolved_ws.mkdir(parents=True, exist_ok=True)

    projects: list[dict[str, Any]] = []
    for entry in resolved_ws.iterdir():
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        try:
            clean_name = validate_project_name(entry.name)
        except ValueError:
            continue
        meta = _read_project_json(entry, clean_name)
        chat_count, file_count = _count_project_items(entry / "chats", entry / "files")
        projects.append(
            {
                **meta,
                "chat_count": chat_count,
                "file_count": file_count,
                "path": str(entry),
            }
        )

    projects.sort(key=lambda p: (p.get("updated_at") or "", p["name"].lower()), reverse=True)
    return projects


def create_project(
    workspace_root: Path,
    name: str,
    description: str = "",
    system_prompt: str = "",
    default_model: str = "",
) -> dict[str, Any]:
    """Crée un dossier projet avec project.json, chats/, files/ et .backups/."""
    clean_name, project_dir, chats_dir, files_dir, backups_dir = _project_dir_and_subdirs(
        workspace_root, name
    )
    if project_dir.exists():
        raise FileExistsError(f"Le projet '{clean_name}' existe déjà.")

    project_dir.mkdir(parents=True, exist_ok=False)
    chats_dir.mkdir(exist_ok=True)
    files_dir.mkdir(exist_ok=True)
    backups_dir.mkdir(exist_ok=True)

    now = _utc_now_iso()
    meta = {
        "name": clean_name,
        "description": str(description or "").strip(),
        "system_prompt": str(system_prompt or "").strip(),
        "default_model": str(default_model or "").strip(),
        "created_at": now,
        "updated_at": now,
    }
    atomic_write_json(project_dir / "project.json", meta)
    return {
        **meta,
        "chat_count": 0,
        "file_count": 0,
        "path": str(project_dir),
    }


def get_project(workspace_root: Path, name: str) -> dict[str, Any]:
    """Retourne les métadonnées complètes d'un projet existant."""
    clean_name, project_dir, chats_dir, files_dir, _ = _project_dir_and_subdirs(
        workspace_root, name
    )
    if not project_dir.is_dir():
        raise FileNotFoundError(f"Projet '{clean_name}' introuvable.")

    meta = _read_project_json(project_dir, clean_name)
    chat_count, file_count = _count_project_items(chats_dir, files_dir)
    return {
        **meta,
        "chat_count": chat_count,
        "file_count": file_count,
        "path": str(project_dir),
    }


def update_project(
    workspace_root: Path,
    name: str,
    description: str | None = None,
    system_prompt: str | None = None,
    default_model: str | None = None,
) -> dict[str, Any]:
    """Met à jour project.json (description, system_prompt, default_model) atomiquement."""
    clean_name, project_dir, chats_dir, files_dir, backups_dir = _project_dir_and_subdirs(
        workspace_root, name
    )
    if not project_dir.is_dir():
        raise FileNotFoundError(f"Projet '{clean_name}' introuvable.")

    chats_dir.mkdir(exist_ok=True)
    files_dir.mkdir(exist_ok=True)
    backups_dir.mkdir(exist_ok=True)

    current = _read_project_json(project_dir, clean_name)
    updated_meta = {
        "name": current["name"],
        "description": (
            description.strip() if description is not None else current["description"]
        ),
        "system_prompt": (
            system_prompt.strip() if system_prompt is not None else current["system_prompt"]
        ),
        "default_model": (
            default_model.strip() if default_model is not None else current["default_model"]
        ),
        "created_at": current["created_at"],
        "updated_at": _utc_now_iso(),
    }
    atomic_write_json(project_dir / "project.json", updated_meta)
    chat_count, file_count = _count_project_items(chats_dir, files_dir)
    return {
        **updated_meta,
        "chat_count": chat_count,
        "file_count": file_count,
        "path": str(project_dir),
    }


def _auto_title_from_messages(messages: list[dict[str, Any]]) -> str:
    """Construit un titre lisible (max 60 caractères) depuis le premier message utilisateur."""
    for msg in messages:
        if msg.get("role") == "user":
            raw = " ".join(str(msg.get("content") or "").split())
            if raw:
                return raw[:57] + "…" if len(raw) > 60 else raw
    return DEFAULT_CHAT_TITLE


def _normalize_stored_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nettoie les messages sauvegardés dans le fichier JSON du chat."""
    cleaned: list[dict[str, Any]] = []
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        item: dict[str, Any] = {
            "role": str(msg.get("role") or "user"),
            "content": str(msg.get("content") or ""),
        }
        if msg.get("thinking"):
            item["thinking"] = str(msg["thinking"])
        if msg.get("meta"):
            item["meta"] = str(msg["meta"])
        if isinstance(msg.get("images"), list) and msg["images"]:
            item["images"] = [str(img) for img in msg["images"] if isinstance(img, str)]
        cleaned.append(item)
    return cleaned


def list_chats(workspace_root: Path, project_name: str) -> list[dict[str, Any]]:
    """Liste les résumés des conversations sauvegardées dans <projet>/chats/."""
    clean_name, project_dir, chats_dir, _, _ = _project_dir_and_subdirs(
        workspace_root, project_name
    )
    if not project_dir.is_dir():
        raise FileNotFoundError(f"Projet '{clean_name}' introuvable.")
    if not chats_dir.is_dir():
        return []

    summaries: list[dict[str, Any]] = []
    for path in chats_dir.iterdir():
        if not path.is_file() or path.suffix.lower() != ".json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, dict):
            continue
        msgs = data.get("messages") if isinstance(data.get("messages"), list) else []
        summaries.append(
            {
                "id": str(data.get("id") or path.stem),
                "title": str(data.get("title") or DEFAULT_CHAT_TITLE),
                "model": str(data.get("model") or ""),
                "message_count": len(msgs),
                "created_at": str(data.get("created_at") or ""),
                "updated_at": str(data.get("updated_at") or ""),
            }
        )

    summaries.sort(key=lambda c: (c.get("updated_at") or "", c["id"]), reverse=True)
    return summaries


def create_chat(
    workspace_root: Path,
    project_name: str,
    title: str = DEFAULT_CHAT_TITLE,
    model: str = "",
) -> dict[str, Any]:
    """Crée une nouvelle conversation JSON dans <projet>/chats/."""
    clean_name, project_dir, chats_dir, _, _ = _project_dir_and_subdirs(
        workspace_root, project_name
    )
    if not project_dir.is_dir():
        raise FileNotFoundError(f"Projet '{clean_name}' introuvable.")

    chats_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    chat_id = f"{stamp}-{uuid.uuid4().hex[:6]}"
    chat_path = resolve_safe_path(chats_dir, f"{chat_id}.json")

    now = _utc_now_iso()
    payload = {
        "id": chat_id,
        "project": clean_name,
        "title": str(title or DEFAULT_CHAT_TITLE).strip() or DEFAULT_CHAT_TITLE,
        "model": str(model or "").strip(),
        "messages": [],
        "created_at": now,
        "updated_at": now,
    }
    atomic_write_json(chat_path, payload)
    _touch_project_updated_at(project_dir, clean_name)
    return payload


def get_chat(workspace_root: Path, project_name: str, chat_id: str) -> dict[str, Any]:
    """Lit une conversation JSON complète depuis <projet>/chats/."""
    clean_name, project_dir, chats_dir, _, _ = _project_dir_and_subdirs(
        workspace_root, project_name
    )
    if not project_dir.is_dir():
        raise FileNotFoundError(f"Projet '{clean_name}' introuvable.")

    clean_id = validate_chat_id(chat_id)
    chat_path = resolve_safe_path(chats_dir, f"{clean_id}.json")
    if not chat_path.is_file():
        raise FileNotFoundError(f"Conversation '{clean_id}' introuvable.")

    try:
        data = json.loads(chat_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Fichier de conversation corrompu ({clean_id}) : {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Format de conversation invalide ({clean_id}).")
    return data


def save_chat(
    workspace_root: Path,
    project_name: str,
    chat_id: str,
    messages: list[dict[str, Any]],
    title: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Sauvegarde les messages, le titre et le modèle d'une conversation existante."""
    clean_name, project_dir, chats_dir, _, _ = _project_dir_and_subdirs(
        workspace_root, project_name
    )
    existing = get_chat(workspace_root, clean_name, chat_id)
    clean_id = existing["id"]
    chat_path = resolve_safe_path(chats_dir, f"{clean_id}.json")

    normalized_messages = _normalize_stored_messages(messages)

    current_title = str(existing.get("title") or "").strip()
    if title is not None and title.strip():
        resolved_title = title.strip()
    elif not current_title or current_title == DEFAULT_CHAT_TITLE:
        resolved_title = _auto_title_from_messages(normalized_messages)
    else:
        resolved_title = current_title

    resolved_model = (
        model.strip() if model is not None else str(existing.get("model") or "")
    )
    now = _utc_now_iso()
    updated_chat = {
        "id": clean_id,
        "project": clean_name,
        "title": resolved_title,
        "model": resolved_model,
        "messages": normalized_messages,
        "created_at": str(existing.get("created_at") or now),
        "updated_at": now,
    }
    atomic_write_json(chat_path, updated_chat)
    _touch_project_updated_at(project_dir, clean_name)
    return updated_chat


def delete_chat(workspace_root: Path, project_name: str, chat_id: str) -> dict[str, Any]:
    """Supprime une conversation JSON de <projet>/chats/."""
    clean_name, project_dir, chats_dir, _, _ = _project_dir_and_subdirs(
        workspace_root, project_name
    )
    if not project_dir.is_dir():
        raise FileNotFoundError(f"Projet '{clean_name}' introuvable.")

    clean_id = validate_chat_id(chat_id)
    chat_path = resolve_safe_path(chats_dir, f"{clean_id}.json")
    if not chat_path.is_file():
        raise FileNotFoundError(f"Conversation '{clean_id}' introuvable.")

    chat_path.unlink()
    _touch_project_updated_at(project_dir, clean_name)
    return {"deleted": True, "id": clean_id}
