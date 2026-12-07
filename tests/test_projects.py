"""Tests du gestionnaire de projets et de la persistance des conversations JSON."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.projects import (
    create_chat,
    create_project,
    delete_chat,
    get_chat,
    get_project,
    list_chats,
    list_projects,
    save_chat,
    update_project,
    validate_chat_id,
)


def test_create_list_get_and_update_project(tmp_path: Path) -> None:
    ws = tmp_path / "workspace"
    created = create_project(
        ws,
        name="ProjetAlpha",
        description="Tests locaux",
        system_prompt="Réponds en français.",
        default_model="qwen2.5:14b",
    )
    assert created["name"] == "ProjetAlpha"
    assert created["chat_count"] == 0
    assert created["file_count"] == 0

    proj_dir = ws / "ProjetAlpha"
    assert (proj_dir / "project.json").is_file()
    assert (proj_dir / "chats").is_dir()
    assert (proj_dir / "files").is_dir()
    assert (proj_dir / ".backups").is_dir()

    # Doublon interdit
    with pytest.raises(FileExistsError):
        create_project(ws, name="ProjetAlpha")

    # Noms invalides interdits
    with pytest.raises(ValueError):
        create_project(ws, name="../hack")
    with pytest.raises(ValueError):
        create_project(ws, name="CON")

    # Liste et lecture
    listed = list_projects(ws)
    assert len(listed) == 1
    assert listed[0]["name"] == "ProjetAlpha"

    fetched = get_project(ws, "ProjetAlpha")
    assert fetched["system_prompt"] == "Réponds en français."

    # Mise à jour partielle
    updated = update_project(
        ws,
        "ProjetAlpha",
        system_prompt="Sois bref et technique.",
    )
    assert updated["description"] == "Tests locaux"
    assert updated["system_prompt"] == "Sois bref et technique."
    assert updated["default_model"] == "qwen2.5:14b"

    disk_meta = json.loads((proj_dir / "project.json").read_text(encoding="utf-8"))
    assert disk_meta["system_prompt"] == "Sois bref et technique."


def test_project_chat_crud_and_auto_title(tmp_path: Path) -> None:
    ws = tmp_path / "workspace"
    create_project(ws, name="ProjetChat")

    created = create_chat(ws, "ProjetChat", model="llama3.2:latest")
    chat_id = created["id"]
    assert created["title"] == "Nouvelle conversation"
    assert created["messages"] == []

    # Sauvegarde avec auto-génération du titre depuis le premier message user
    saved = save_chat(
        ws,
        "ProjetChat",
        chat_id,
        messages=[
            {"role": "user", "content": "Explique   comment fonctionne\nOllama en local ?"},
            {
                "role": "assistant",
                "content": "Ollama expose une API REST locale.",
                "thinking": "Analyser la question.",
                "meta": "12 tokens · 45 tok/s",
            },
        ],
        model="llama3.2:latest",
    )
    assert saved["title"] == "Explique comment fonctionne Ollama en local ?"
    assert len(saved["messages"]) == 2
    assert saved["messages"][1]["thinking"] == "Analyser la question."

    # Lecture et liste
    loaded = get_chat(ws, "ProjetChat", chat_id)
    assert loaded == saved

    chats = list_chats(ws, "ProjetChat")
    assert len(chats) == 1
    assert chats[0]["id"] == chat_id
    assert chats[0]["message_count"] == 2

    # Sécurité chat_id
    with pytest.raises(ValueError):
        validate_chat_id("../secret")
    with pytest.raises(ValueError):
        get_chat(ws, "ProjetChat", "../secret")

    # Suppression
    del_res = delete_chat(ws, "ProjetChat", chat_id)
    assert del_res == {"deleted": True, "id": chat_id}
    assert list_chats(ws, "ProjetChat") == []
    with pytest.raises(FileNotFoundError):
        get_chat(ws, "ProjetChat", chat_id)
