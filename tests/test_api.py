"""Tests des endpoints FastAPI (frontend, settings, hardware, modèles et chat streaming)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.main import app
from backend.ollama_client import (
    OllamaConnectionError,
    OllamaModelNotFoundError,
    parse_model_bio,
)


class FakeOllamaClient:
    """Mock propre du client Ollama pour les tests API sans dépendre du daemon local."""

    def __init__(self, base_url: str, online: bool = True) -> None:
        self.base_url = base_url
        self.online = online
        self.last_chat_kwargs: dict[str, Any] | None = None

    async def check_health(self) -> dict[str, Any]:
        if not self.online:
            return {
                "online": False,
                "version": None,
                "base_url": self.base_url,
                "error": "Connection refused",
            }
        return {
            "online": True,
            "version": "0.12.0",
            "base_url": self.base_url,
            "error": None,
        }

    async def list_models(self) -> list[dict[str, Any]]:
        if not self.online:
            raise OllamaConnectionError("Ollama hors ligne")
        return [
            {
                "name": "hf.co/user/model:Q4_K_M",
                "size_bytes": 4_500_000_000,
                "size_gb": 4.19,
                "modified_at": "2026-12-07T10:00:00Z",
                "digest": "sha256:abc",
                "family": "llama",
                "parameter_size": "8.0B",
                "quantization_level": "Q4_K_M",
            }
        ]

    async def get_model_info(self, model_name: str) -> dict[str, Any]:
        if not self.online:
            raise OllamaConnectionError("Ollama hors ligne")
        if model_name != "hf.co/user/model:Q4_K_M":
            raise OllamaModelNotFoundError(f"Modèle '{model_name}' introuvable.")
        return parse_model_bio(
            model_name,
            {
                "capabilities": ["completion", "vision"],
                "details": {
                    "family": "llama",
                    "families": ["llama", "clip"],
                    "parameter_size": "8.0B",
                    "quantization_level": "Q4_K_M",
                },
                "model_info": {
                    "general.architecture": "llama",
                    "llama.context_length": 131072,
                },
            },
        )

    async def unload_model(self, model_name: str) -> dict[str, Any]:
        if not self.online:
            raise OllamaConnectionError("Ollama hors ligne")
        return {"unloaded": True, "model": model_name}

    async def list_running_models(self) -> list[dict[str, Any]]:
        if not self.online:
            raise OllamaConnectionError("Ollama hors ligne")
        return [
            {
                "name": "hf.co/user/model:Q4_K_M",
                "size_bytes": 4_500_000_000,
                "size_gb": 4.19,
                "size_vram_bytes": 4_500_000_000,
                "size_vram_gb": 4.19,
                "expires_at": "2026-12-07T11:10:00Z",
            }
        ]

    async def unload_all_models(self) -> dict[str, Any]:
        if not self.online:
            raise OllamaConnectionError("Ollama hors ligne")
        return {
            "unloaded_models": ["hf.co/user/model:Q4_K_M"],
            "failed_models": [],
            "count": 1,
            "already_empty": False,
        }

    async def pull_model_stream(
        self,
        model: str,
        is_disconnected=None,
    ) -> AsyncIterator[dict[str, Any]]:
        yield {"type": "progress", "status": "downloading", "completed": 50, "total": 100, "percent": 50.0}
        yield {"type": "done", "model": model}

    async def chat_stream(
        self,
        model: str,
        messages: list[dict[str, Any]],
        options: dict[str, Any] | None = None,
        keep_alive: str | int = "5m",
        is_disconnected=None,
    ) -> AsyncIterator[dict[str, Any]]:
        self.last_chat_kwargs = {
            "model": model,
            "messages": messages,
            "options": options,
            "keep_alive": keep_alive,
        }
        yield {"type": "token", "content": "Bonjour ", "thinking": ""}
        yield {"type": "token", "content": "Arsène !", "thinking": ""}
        yield {
            "type": "done",
            "eval_count": 5,
            "prompt_eval_count": 12,
            "total_duration_ms": 150.0,
            "tokens_per_sec": 33.3,
        }


def _configure_test_app(tmp_path: Path, online: bool = True) -> FakeOllamaClient:
    fake_client = FakeOllamaClient("http://127.0.0.1:11434", online=online)
    app.state.config_path = tmp_path / "config.json"
    app.state.ollama_client_factory = lambda base_url: fake_client
    return fake_client


def test_frontend_routes_served(tmp_path: Path) -> None:
    _configure_test_app(tmp_path)
    with TestClient(app) as client:
        r_index = client.get("/")
        assert r_index.status_code == 200
        assert "Easy Ollama Harness" in r_index.text
        assert "open-about-btn" in r_index.text
        assert "about-modal" in r_index.text
        assert "Arrssenne" in r_index.text
        assert "https://github.com/arrssenne/easy-ollama-harness" in r_index.text
        assert "@gmail.com" not in r_index.text
        assert "mailto:" not in r_index.text
        assert 'data-tab="projects"' in r_index.text
        assert 'data-tab="files"' in r_index.text
        assert 'data-tab="hf"' in r_index.text
        assert "view-projects" in r_index.text
        assert "view-files" in r_index.text
        assert "view-hf" in r_index.text
        assert "file-confirm-modal" in r_index.text
        assert "active-project-select" in r_index.text

        r_css = client.get("/static/style.css")
        assert r_css.status_code == 200

        r_js = client.get("/static/app.js")
        assert r_js.status_code == 200


def test_settings_and_hardware_endpoints(tmp_path: Path) -> None:
    _configure_test_app(tmp_path)
    with TestClient(app) as client:
        r_hw = client.get("/api/hardware")
        assert r_hw.status_code == 200
        hw = r_hw.json()
        assert "ram" in hw and hw["ram"]["total_mb"] > 0

        r_get = client.get("/api/settings")
        assert r_get.status_code == 200
        assert r_get.json()["num_ctx"] == 8192

        r_put = client.put("/api/settings", json={"num_ctx": 32768, "temperature": 0.4})
        assert r_put.status_code == 200
        assert r_put.json()["num_ctx"] == 32768
        assert r_put.json()["temperature"] == 0.4

        r_bad = client.put("/api/settings", json={"num_ctx": 10})
        assert r_bad.status_code == 422


def test_models_and_model_info_with_slashes_and_colons(tmp_path: Path) -> None:
    _configure_test_app(tmp_path, online=True)
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["ollama_online"] is True

        r_list = client.get("/api/models")
        assert r_list.status_code == 200
        assert r_list.json()["models"][0]["name"] == "hf.co/user/model:Q4_K_M"

        r_info = client.get("/api/models/info", params={"name": "hf.co/user/model:Q4_K_M"})
        assert r_info.status_code == 200
        bio = r_info.json()
        assert bio["capabilities"]["vision"] is True
        assert bio["context_length"] == 131072

        r_missing = client.get("/api/models/info", params={"name": "inconnu:latest"})
        assert r_missing.status_code == 404


def test_models_returns_503_when_ollama_offline(tmp_path: Path) -> None:
    _configure_test_app(tmp_path, online=False)
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["ollama_online"] is False

        r_list = client.get("/api/models")
        assert r_list.status_code == 503


def test_chat_streaming_ndjson_injects_settings_and_system_prompt(tmp_path: Path) -> None:
    fake = _configure_test_app(tmp_path, online=True)
    with TestClient(app) as client:
        client.put("/api/settings", json={"num_ctx": 16384, "temperature": 0.2})

        with client.stream(
            "POST",
            "/api/chat",
            json={
                "model": "hf.co/user/model:Q4_K_M",
                "system_prompt": "Tu es concis.",
                "messages": [{"role": "user", "content": "Salut"}],
            },
        ) as resp:
            assert resp.status_code == 200
            lines = [json.loads(line) for line in resp.iter_lines() if line]

        assert [e["type"] for e in lines] == ["token", "token", "done"]
        assert lines[0]["content"] + lines[1]["content"] == "Bonjour Arsène !"
        assert fake.last_chat_kwargs is not None
        assert fake.last_chat_kwargs["options"] == {"num_ctx": 16384, "temperature": 0.2}
        assert fake.last_chat_kwargs["messages"][0] == {"role": "system", "content": "Tu es concis."}


def test_running_models_unload_all_and_ollama_info(tmp_path: Path) -> None:
    _configure_test_app(tmp_path, online=True)
    with TestClient(app) as client:
        r_run = client.get("/api/models/running")
        assert r_run.status_code == 200
        assert r_run.json()["count"] == 1
        assert r_run.json()["total_vram_gb"] == 4.19

        r_unload_all = client.post("/api/models/unload-all")
        assert r_unload_all.status_code == 200
        assert r_unload_all.json()["count"] == 1
        assert r_unload_all.json()["unloaded_models"] == ["hf.co/user/model:Q4_K_M"]

        r_info = client.get("/api/ollama/info")
        assert r_info.status_code == 200
        info = r_info.json()
        assert info["server_online"] is True
        assert "models_dir" in info

    _configure_test_app(tmp_path, online=False)
    with TestClient(app) as client:
        assert client.get("/api/models/running").status_code == 503
        assert client.post("/api/models/unload-all").status_code == 503
        r_info_off = client.get("/api/ollama/info")
        assert r_info_off.status_code == 200
        assert r_info_off.json()["server_online"] is False


def test_projects_and_chats_api_and_system_prompt_injection(tmp_path: Path) -> None:
    fake = _configure_test_app(tmp_path, online=True)
    ws_dir = tmp_path / "workspace"
    with TestClient(app) as client:
        # Isoler workspace_root dans tmp_path
        r_set = client.put("/api/settings", json={"workspace_root": str(ws_dir)})
        assert r_set.status_code == 200

        # Liste vide initiale
        r_empty = client.get("/api/projects")
        assert r_empty.status_code == 200
        assert r_empty.json()["projects"] == []

        # Création projet
        r_create = client.post(
            "/api/projects",
            json={
                "name": "AtelierKrea",
                "description": "Prompts Krea",
                "system_prompt": "Tu es expert Krea.",
                "default_model": "hf.co/user/model:Q4_K_M",
            },
        )
        assert r_create.status_code == 201
        assert r_create.json()["name"] == "AtelierKrea"

        # Doublon -> 409, nom invalide -> 422, inexistant -> 404
        assert client.post("/api/projects", json={"name": "AtelierKrea"}).status_code == 409
        assert client.post("/api/projects", json={"name": "CON"}).status_code == 422
        assert client.get("/api/projects/Introuvable").status_code == 404

        # Lecture & mise à jour projet
        r_upd = client.put(
            "/api/projects/AtelierKrea",
            json={"system_prompt": "Réponds uniquement en JSON."},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["system_prompt"] == "Réponds uniquement en JSON."

        # Injection automatique du system_prompt du projet dans /api/chat
        with client.stream(
            "POST",
            "/api/chat",
            json={
                "model": "hf.co/user/model:Q4_K_M",
                "project_name": "AtelierKrea",
                "messages": [{"role": "user", "content": "Test"}],
            },
        ) as resp:
            assert resp.status_code == 200
            _ = list(resp.iter_lines())
        assert fake.last_chat_kwargs is not None
        assert fake.last_chat_kwargs["messages"][0] == {
            "role": "system",
            "content": "Réponds uniquement en JSON.",
        }

        # Cycle complet chats (POST -> PUT -> GET -> LIST -> DELETE)
        r_chat_new = client.post(
            "/api/projects/AtelierKrea/chats",
            json={"model": "hf.co/user/model:Q4_K_M"},
        )
        assert r_chat_new.status_code == 201
        chat_id = r_chat_new.json()["id"]

        r_chat_save = client.put(
            f"/api/projects/AtelierKrea/chats/{chat_id}",
            json={
                "messages": [
                    {"role": "user", "content": "Bonjour le projet"},
                    {"role": "assistant", "content": "Salut !"},
                ]
            },
        )
        assert r_chat_save.status_code == 200
        assert r_chat_save.json()["title"] == "Bonjour le projet"

        r_chat_list = client.get("/api/projects/AtelierKrea/chats")
        assert r_chat_list.status_code == 200
        assert len(r_chat_list.json()["chats"]) == 1

        r_chat_get = client.get(f"/api/projects/AtelierKrea/chats/{chat_id}")
        assert r_chat_get.status_code == 200
        assert len(r_chat_get.json()["messages"]) == 2

        r_chat_del = client.delete(f"/api/projects/AtelierKrea/chats/{chat_id}")
        assert r_chat_del.status_code == 200
        assert client.get(f"/api/projects/AtelierKrea/chats/{chat_id}").status_code == 404


def test_project_files_api_and_vision_chat_proposals(tmp_path: Path) -> None:
    fake = _configure_test_app(tmp_path, online=True)
    ws_dir = tmp_path / "workspace"
    with TestClient(app) as client:
        assert client.put("/api/settings", json={"workspace_root": str(ws_dir)}).status_code == 200
        assert client.post("/api/projects", json={"name": "ProjetFichiers"}).status_code == 201

        # Preview ne modifie pas le disque
        r_prev = client.post(
            "/api/projects/ProjetFichiers/files/preview-write",
            json={"path": "scripts/hello.py", "content": "print('v1')\n"},
        )
        assert r_prev.status_code == 200
        assert r_prev.json()["exists"] is False
        assert r_prev.json()["will_backup"] is False
        assert client.get("/api/projects/ProjetFichiers/files").json()["files"] == []

        # Commit création
        r_comm1 = client.post(
            "/api/projects/ProjetFichiers/files/commit-write",
            json={"path": "scripts/hello.py", "content": "print('v1')\n"},
        )
        assert r_comm1.status_code == 200
        assert r_comm1.json()["backup_path"] is None

        # Lecture
        r_read = client.post(
            "/api/projects/ProjetFichiers/files/read",
            json={"path": "scripts/hello.py"},
        )
        assert r_read.status_code == 200
        assert r_read.json()["content"] == "print('v1')\n"

        # Commit modification -> backup automatique dans .backups/
        r_comm2 = client.post(
            "/api/projects/ProjetFichiers/files/commit-write",
            json={"path": "scripts/hello.py", "content": "print('v2')\n"},
        )
        assert r_comm2.status_code == 200
        assert r_comm2.json()["backup_path"] is not None

        listing = client.get("/api/projects/ProjetFichiers/files").json()
        assert len(listing["files"]) == 1
        assert len(listing["backups"]) == 1

        # Traversée rejetée
        assert (
            client.post(
                "/api/projects/ProjetFichiers/files/read",
                json={"path": "../project.json"},
            ).status_code
            == 422
        )

        # Chat avec image Vision + allow_file_proposals
        with client.stream(
            "POST",
            "/api/chat",
            json={
                "model": "hf.co/user/model:Q4_K_M",
                "project_name": "ProjetFichiers",
                "allow_file_proposals": True,
                "messages": [
                    {
                        "role": "user",
                        "content": "Analyse cette image",
                        "images": ["data:image/png;base64,iVBORw0KGgo="],
                    }
                ],
            },
        ) as resp:
            assert resp.status_code == 200
            _ = list(resp.iter_lines())
        assert fake.last_chat_kwargs is not None
        assert fake.last_chat_kwargs["messages"][0]["role"] == "system"
        assert "```file:" in fake.last_chat_kwargs["messages"][0]["content"]
        assert fake.last_chat_kwargs["messages"][1]["images"] == ["data:image/png;base64,iVBORw0KGgo="]


def test_hf_search_assistant_and_ollama_pull_api(tmp_path: Path) -> None:
    fake = _configure_test_app(tmp_path, online=True)

    async def mock_hf_search(**kwargs):
        return [
            {
                "id": "bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF",
                "author": "bartowski",
                "downloads": 9000,
                "likes": 150,
                "last_modified": "2026-12-01T00:00:00Z",
                "tags": ["gguf", "abliterated"],
                "is_gguf": True,
                "uncensored_hint": True,
                "uncensored_terms": ["abliterated"],
                "ollama_pull_target": "hf.co/bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF",
                "ollama_run_cmd": "ollama run hf.co/bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF",
                "hf_url": "https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF",
            }
        ]

    app.state.hf_search_func = mock_hf_search
    try:
        with TestClient(app) as client:
            r_hf = client.get(
                "/api/hf/search",
                params={"q": "qwen", "gguf_only": True, "uncensored_only": True},
            )
            assert r_hf.status_code == 200
            data = r_hf.json()
            assert data["count"] == 1
            assert data["models"][0]["uncensored_hint"] is True

            # Mini-chat conseiller HF (vérifie injection matériel + résultats HF)
            with client.stream(
                "POST",
                "/api/hf/assistant",
                json={
                    "model": "hf.co/user/model:Q4_K_M",
                    "messages": [{"role": "user", "content": "Un modèle adapté à ma VRAM ?"}],
                    "search_results": data["models"],
                },
            ) as resp:
                assert resp.status_code == 200
                evts = [json.loads(line) for line in resp.iter_lines() if line]
            assert evts[-1]["type"] == "done"
            sys_content = fake.last_chat_kwargs["messages"][0]["content"]
            assert "RAM système" in sys_content
            assert "bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF" in sys_content

            # Pull Ollama en streaming
            with client.stream(
                "POST",
                "/api/models/pull",
                json={"model": "hf.co/bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF:Q4_K_M"},
            ) as pull_resp:
                assert pull_resp.status_code == 200
                pull_evts = [json.loads(line) for line in pull_resp.iter_lines() if line]
            assert pull_evts[0]["type"] == "progress"
            assert pull_evts[-1] == {
                "type": "done",
                "model": "hf.co/bartowski/Qwen2.5-7B-Instruct-abliterated-GGUF:Q4_K_M",
            }
    finally:
        app.state.hf_search_func = None
