"""Tests du client Hugging Face (normalisation, recherche GGUF et filtres)."""

from __future__ import annotations

import httpx
import pytest

from backend.hf_client import HFSearchError, normalize_hf_model, search_gguf_models


def test_normalize_hf_model_detects_gguf_and_uncensored() -> None:
    raw = {
        "id": "bartowski/Llama-3.1-8B-abliterated-GGUF",
        "downloads": 12500,
        "likes": 240,
        "lastModified": "2026-12-01T12:00:00Z",
        "tags": ["gguf", "llama", "uncensored"],
    }
    norm = normalize_hf_model(raw)
    assert norm["id"] == "bartowski/Llama-3.1-8B-abliterated-GGUF"
    assert norm["author"] == "bartowski"
    assert norm["is_gguf"] is True
    assert norm["uncensored_hint"] is True
    assert "abliterated" in norm["uncensored_terms"]
    assert norm["ollama_run_cmd"] == "ollama run hf.co/bartowski/Llama-3.1-8B-abliterated-GGUF"
    assert norm["hf_url"] == "https://huggingface.co/bartowski/Llama-3.1-8B-abliterated-GGUF"


@pytest.mark.anyio
async def test_search_gguf_models_params_and_uncensored_filter(monkeypatch) -> None:
    captured: dict = {}
    sample_payload = [
        {
            "id": "user/Standard-Model-GGUF",
            "downloads": 5000,
            "likes": 40,
            "tags": ["gguf"],
        },
        {
            "id": "user/Cool-Uncensored-8B-GGUF",
            "downloads": 3000,
            "likes": 90,
            "tags": ["gguf", "abliterated"],
        },
    ]

    class MockAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url: str, params=None):
            captured["url"] = url
            captured["params"] = params
            return httpx.Response(200, json=sample_payload, request=httpx.Request("GET", url))

    monkeypatch.setattr("backend.hf_client.httpx.AsyncClient", MockAsyncClient)

    res = await search_gguf_models(query="llama", gguf_only=True, uncensored_only=True, sort="likes", limit=15)
    assert captured["params"]["filter"] == "gguf"
    assert captured["params"]["sort"] == "likes"
    assert "uncensored" in captured["params"]["search"]
    assert len(res) == 1
    assert res[0]["id"] == "user/Cool-Uncensored-8B-GGUF"


@pytest.mark.anyio
async def test_search_gguf_models_raises_hf_search_error_on_network_failure(monkeypatch) -> None:
    class FailingAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url: str, params=None):
            raise httpx.ConnectError("Network down", request=httpx.Request("GET", url))

    monkeypatch.setattr("backend.hf_client.httpx.AsyncClient", FailingAsyncClient)
    with pytest.raises(HFSearchError):
        await search_gguf_models(query="qwen")
