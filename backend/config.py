"""Gestion de la configuration locale (config.json) pour Easy Ollama Harness."""

from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "ollama_base_url": "http://127.0.0.1:11434",
    "workspace_root": "./projects",
    "num_ctx": 8192,
    "temperature": 0.7,
    "keep_alive": "5m",
    "port": 8769,
}

MIN_NUM_CTX = 512
MAX_NUM_CTX = 2097152
MIN_TEMPERATURE = 0.0
MAX_TEMPERATURE = 2.0
MIN_PORT = 1024
MAX_PORT = 65535


def validate_config(data: dict[str, Any]) -> dict[str, Any]:
    """Valide et normalise un dictionnaire de configuration."""
    if not isinstance(data, dict):
        raise ValueError("La configuration doit être un objet JSON.")

    merged = copy.deepcopy(DEFAULT_CONFIG)
    for key in DEFAULT_CONFIG:
        if key in data and data[key] is not None:
            merged[key] = data[key]

    # Validation ollama_base_url
    base_url = merged["ollama_base_url"]
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError("ollama_base_url doit être une URL non vide.")
    base_url = base_url.strip().rstrip("/")
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        raise ValueError("ollama_base_url doit commencer par http:// ou https://.")
    merged["ollama_base_url"] = base_url

    # Validation workspace_root
    workspace_root = merged["workspace_root"]
    if not isinstance(workspace_root, str) or not workspace_root.strip():
        raise ValueError("workspace_root doit être un chemin non vide.")
    merged["workspace_root"] = workspace_root.strip()

    # Validation num_ctx
    num_ctx = merged["num_ctx"]
    if isinstance(num_ctx, bool) or not isinstance(num_ctx, int):
        try:
            if isinstance(num_ctx, float) and not num_ctx.is_integer():
                raise ValueError
            if isinstance(num_ctx, bool):
                raise ValueError
            num_ctx = int(num_ctx)
        except (TypeError, ValueError) as exc:
            raise ValueError("num_ctx doit être un nombre entier.") from exc
    if not (MIN_NUM_CTX <= num_ctx <= MAX_NUM_CTX):
        raise ValueError(
            f"num_ctx doit être compris entre {MIN_NUM_CTX} et {MAX_NUM_CTX}."
        )
    merged["num_ctx"] = num_ctx

    # Validation temperature
    temperature = merged["temperature"]
    if isinstance(temperature, bool):
        raise ValueError("temperature doit être un nombre décimal.")
    try:
        temperature = float(temperature)
    except (TypeError, ValueError) as exc:
        raise ValueError("temperature doit être un nombre valide.") from exc
    if not (MIN_TEMPERATURE <= temperature <= MAX_TEMPERATURE):
        raise ValueError(
            f"temperature doit être comprise entre {MIN_TEMPERATURE} et {MAX_TEMPERATURE}."
        )
    merged["temperature"] = round(temperature, 4)

    # Validation keep_alive
    keep_alive = merged["keep_alive"]
    if isinstance(keep_alive, bool):
        raise ValueError("keep_alive doit être une durée (ex. '5m') ou un entier >= -1.")
    if isinstance(keep_alive, int):
        if keep_alive < -1:
            raise ValueError("keep_alive entier doit être >= -1.")
    elif isinstance(keep_alive, str):
        keep_alive = keep_alive.strip()
        if not keep_alive:
            raise ValueError("keep_alive ne peut pas être vide.")
    else:
        raise ValueError("keep_alive doit être une chaîne (ex. '5m') ou un entier.")
    merged["keep_alive"] = keep_alive

    # Validation port
    port = merged["port"]
    if isinstance(port, bool) or not isinstance(port, int):
        try:
            if isinstance(port, bool) or (isinstance(port, float) and not port.is_integer()):
                raise ValueError
            port = int(port)
        except (TypeError, ValueError) as exc:
            raise ValueError("port doit être un entier.") from exc
    if not (MIN_PORT <= port <= MAX_PORT):
        raise ValueError(f"port doit être compris entre {MIN_PORT} et {MAX_PORT}.")
    merged["port"] = port

    return merged


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    """Écrit un fichier JSON de façon atomique via fichier temporaire + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def load_config(
    config_path: Path = DEFAULT_CONFIG_PATH, create_if_missing: bool = True
) -> dict[str, Any]:
    """Charge config.json, fusionne avec DEFAULT_CONFIG et crée le fichier si absent."""
    if not config_path.exists():
        validated = validate_config(DEFAULT_CONFIG)
        if create_if_missing:
            atomic_write_json(config_path, validated)
        return validated

    try:
        raw_text = config_path.read_text(encoding="utf-8")
        raw_data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"config.json contient du JSON invalide : {exc}") from exc

    return validate_config(raw_data)


def save_config(
    updates: dict[str, Any], config_path: Path = DEFAULT_CONFIG_PATH
) -> dict[str, Any]:
    """Met à jour et sauvegarde config.json de façon atomique."""
    if not isinstance(updates, dict):
        raise ValueError("Les paramètres à enregistrer doivent être un objet JSON.")

    current = (
        load_config(config_path, create_if_missing=False)
        if config_path.exists()
        else copy.deepcopy(DEFAULT_CONFIG)
    )
    merged = {**current, **updates}
    validated = validate_config(merged)
    atomic_write_json(config_path, validated)
    return validated


def resolve_workspace_root(
    config: dict[str, Any], project_root: Path = PROJECT_ROOT
) -> Path:
    """Résout le chemin du répertoire principal des projets et le crée si besoin."""
    raw_root = str(config.get("workspace_root", DEFAULT_CONFIG["workspace_root"]))
    candidate = Path(raw_root).expanduser()
    if not candidate.is_absolute():
        candidate = project_root / candidate
    resolved = candidate.resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved
