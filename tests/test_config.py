"""Tests de gestion et validation de config.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.config import (
    DEFAULT_CONFIG,
    load_config,
    resolve_workspace_root,
    save_config,
    validate_config,
)


def test_load_config_creates_default_file(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    assert not cfg_path.exists()

    cfg = load_config(cfg_path, create_if_missing=True)
    assert cfg_path.exists()
    assert cfg == DEFAULT_CONFIG

    disk_data = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert disk_data["port"] == 8769
    assert disk_data["num_ctx"] == 8192


def test_save_config_merges_and_persists(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    load_config(cfg_path, create_if_missing=True)

    updated = save_config(
        {
            "num_ctx": 256000,
            "temperature": 0.35,
            "ollama_base_url": "http://127.0.0.1:11434/",
        },
        cfg_path,
    )
    assert updated["num_ctx"] == 256000
    assert updated["temperature"] == 0.35
    assert updated["ollama_base_url"] == "http://127.0.0.1:11434"

    reloaded = load_config(cfg_path)
    assert reloaded == updated


@pytest.mark.parametrize(
    "bad_updates",
    [
        {"num_ctx": 128},
        {"num_ctx": 9999999},
        {"num_ctx": True},
        {"temperature": -0.1},
        {"temperature": 2.5},
        {"temperature": False},
        {"ollama_base_url": "ftp://localhost:11434"},
        {"ollama_base_url": ""},
        {"workspace_root": "   "},
        {"port": 80},
        {"keep_alive": ""},
    ],
)
def test_validate_config_rejects_invalid_values(bad_updates: dict) -> None:
    candidate = {**DEFAULT_CONFIG, **bad_updates}
    with pytest.raises(ValueError):
        validate_config(candidate)


def test_resolve_workspace_root_relative_and_creates_dir(tmp_path: Path) -> None:
    cfg = {**DEFAULT_CONFIG, "workspace_root": "./mes_projets"}
    resolved = resolve_workspace_root(cfg, project_root=tmp_path)
    assert resolved == (tmp_path / "mes_projets").resolve()
    assert resolved.is_dir()
