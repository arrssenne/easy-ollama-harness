"""Tests du client Ollama et de l'analyseur de fiche modèle (parse_model_bio)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import httpx
import pytest

from backend.ollama_client import (
    OllamaClient,
    detect_ollama_installation,
    parse_model_bio,
    parse_ollama_cli_version,
    strip_data_url_prefix,
)


def test_strip_data_url_prefix() -> None:
    assert strip_data_url_prefix("data:image/png;base64,iVBORw0KGgo=") == "iVBORw0KGgo="
    assert strip_data_url_prefix("  abc123==  ") == "abc123=="


def test_parse_model_bio_text_tools_and_uncensored_hint() -> None:
    show_data = {
        "capabilities": ["completion", "tools"],
        "details": {
            "family": "llama",
            "families": ["llama"],
            "parameter_size": "8.0B",
            "quantization_level": "Q4_K_M",
        },
        "model_info": {
            "general.architecture": "llama",
            "llama.context_length": 131072,
        },
        "parameters": "temperature 0.7\nnum_ctx 8192\n",
        "system": "You are an uncensored helpful assistant.",
        "modelfile": "FROM hf.co/mlabonne/Llama-3.1-8B-abliterated:Q4_K_M",
        "template": "{{ if .Tools }}...{{ end }}",
    }

    bio = parse_model_bio("hf.co/mlabonne/Llama-3.1-8B-abliterated:Q4_K_M", show_data)
    assert bio["architecture"] == "llama"
    assert bio["parameter_size"] == "8.0B"
    assert bio["quantization"] == "Q4_K_M"
    assert bio["context_length"] == 131072
    assert bio["default_num_ctx"] == 8192
    assert bio["capabilities"]["vision"] is False
    assert bio["capabilities"]["tools"] is True
    assert bio["uncensored_hint"]["detected"] is True
    assert "abliterated" in bio["uncensored_hint"]["matched_terms"]
    assert "uncensored" in bio["uncensored_hint"]["matched_terms"]


def test_parse_model_bio_vision_fallback_and_thinking() -> None:
    show_data = {
        "capabilities": ["vision", "thinking"],
        "details": {
            "family": "qwen25vl",
            "families": ["qwen25vl", "clip"],
            "quantization_level": "Q8_0",
        },
        "model_info": {
            "general.architecture": "qwen25vl",
            "general.parameter_count": 7250000000,
            "qwen25vl.context_length": 32768,
            "qwen25vl.vision.block_count": 32,
        },
        "template": "<think>{{ .Prompt }}</think>",
    }

    bio = parse_model_bio("qwen2.5-vl:7b", show_data)
    assert bio["capabilities"]["vision"] is True
    assert bio["capabilities"]["thinking"] is True
    assert bio["parameter_size"] == "7.2B" or bio["parameter_size"] == "7.3B"
    assert bio["context_length"] == 32768
    assert bio["uncensored_hint"]["detected"] is False


@pytest.mark.parametrize(
    "raw_output,expected",
    [
        ("ollama version is 0.40.19\n", "0.40.19"),
        (
            "Warning: could not connect to a running Ollama instance\nWarning: client version is 0.40.19\n",
            "0.40.19",
        ),
        ("unexpected output", None),
    ],
)
def test_parse_ollama_cli_version(raw_output: str, expected: str | None) -> None:
    assert parse_ollama_cli_version(raw_output) == expected


def test_detect_ollama_installation_with_env_and_blobs(monkeypatch, tmp_path: Path) -> None:
    models_dir = tmp_path / "custom_ollama_models"
    blobs_dir = models_dir / "blobs"
    blobs_dir.mkdir(parents=True)
    (blobs_dir / "sha256-test").write_bytes(b"x" * 1024)

    monkeypatch.setenv("OLLAMA_MODELS", str(models_dir))
    monkeypatch.setattr("backend.ollama_client.shutil.which", lambda name: r"D:\Ollama\App\ollama.exe")

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout="Warning: client version is 0.40.19\n",
            stderr="",
        )

    monkeypatch.setattr("backend.ollama_client.subprocess.run", fake_run)

    info = detect_ollama_installation(
        server_health={"online": False, "version": None, "base_url": "http://127.0.0.1:11434"}
    )
    assert info["cli_found"] is True
    assert info["cli_path"] == r"D:\Ollama\App\ollama.exe"
    assert info["cli_version"] == "0.40.19"
    assert info["models_dir"] == str(models_dir)
    assert info["models_dir_source"] == "env:OLLAMA_MODELS"
    assert info["models_dir_exists"] is True
    assert info["models_blobs_gb"] == 0.0
    assert info["models_dir_free_gb"] is not None


@pytest.mark.anyio
async def test_unload_all_models_and_generate_fallback(monkeypatch) -> None:
    calls: list[tuple[str, str, dict | None]] = []
    running_payload = {"models": [{"name": "llama3:8b", "size": 4_000_000_000, "size_vram": 4_000_000_000}]}

    class MockAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url: str):
            calls.append(("GET", url, None))
            return httpx.Response(200, json=running_payload, request=httpx.Request("GET", url))

        async def post(self, url: str, json=None):
            calls.append(("POST", url, json))
            if url == "/api/chat":
                return httpx.Response(400, json={"error": "does not support chat"}, request=httpx.Request("POST", url))
            return httpx.Response(200, json={"done": True}, request=httpx.Request("POST", url))

    monkeypatch.setattr("backend.ollama_client.httpx.AsyncClient", MockAsyncClient)
    client = OllamaClient("http://127.0.0.1:11434")

    res = await client.unload_all_models()
    assert res["already_empty"] is False
    assert res["count"] == 1
    assert res["unloaded_models"] == ["llama3:8b"]
    assert ("POST", "/api/generate", {"model": "llama3:8b", "keep_alive": 0}) in calls

    running_payload["models"] = []
    empty_res = await client.unload_all_models()
    assert empty_res["already_empty"] is True
    assert empty_res["count"] == 0


@pytest.mark.anyio
async def test_pull_model_stream_progress_and_done(monkeypatch) -> None:
    ndjson_lines = [
        '{"status": "pulling manifest"}',
        '{"status": "downloading", "completed": 50, "total": 100}',
        '{"status": "success"}',
    ]

    class MockStreamResponse:
        status_code = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def aiter_lines(self):
            for line in ndjson_lines:
                yield line

    class MockAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def stream(self, method: str, url: str, json=None):
            return MockStreamResponse()

    monkeypatch.setattr("backend.ollama_client.httpx.AsyncClient", MockAsyncClient)
    client = OllamaClient("http://127.0.0.1:11434")

    events = [evt async for evt in client.pull_model_stream("hf.co/user/model:Q4_K_M")]
    assert events[0] == {
        "type": "progress",
        "status": "pulling manifest",
        "completed": None,
        "total": None,
        "percent": None,
    }
    assert events[1]["percent"] == 50.0
    assert events[-1] == {"type": "done", "model": "hf.co/user/model:Q4_K_M"}
