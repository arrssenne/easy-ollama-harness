"""Client léger pour la recherche de modèles GGUF sur l'API publique Hugging Face."""

from __future__ import annotations

import os
from typing import Any

import httpx

from backend.ollama_client import UNCENSORED_KEYWORDS

HF_API_URL = "https://huggingface.co/api/models"
ALLOWED_SORTS = {"downloads", "likes", "lastModified"}


class HFSearchError(Exception):
    """Erreur lors de l'interrogation de l'API publique Hugging Face."""


def normalize_hf_model(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalise un objet modèle retourné par https://huggingface.co/api/models."""
    repo_id = str(raw.get("id") or raw.get("modelId") or "").strip()
    author = repo_id.split("/", 1)[0] if "/" in repo_id else ""
    downloads = int(raw.get("downloads") or 0)
    likes = int(raw.get("likes") or 0)
    last_modified = str(raw.get("lastModified") or raw.get("createdAt") or "")

    tags_raw = raw.get("tags") or []
    tags = [str(t) for t in tags_raw if t] if isinstance(tags_raw, list) else []
    tags_lower = [t.lower() for t in tags]

    is_gguf = "gguf" in tags_lower or "gguf" in repo_id.lower()
    search_blob = f"{repo_id} {' '.join(tags)}".lower()
    matched_uncensored = [kw for kw in UNCENSORED_KEYWORDS if kw in search_blob]
    uncensored_hint = len(matched_uncensored) > 0

    return {
        "id": repo_id,
        "author": author,
        "downloads": downloads,
        "likes": likes,
        "last_modified": last_modified,
        "tags": tags[:15],
        "is_gguf": is_gguf,
        "uncensored_hint": uncensored_hint,
        "uncensored_terms": matched_uncensored,
        "ollama_pull_target": f"hf.co/{repo_id}" if repo_id else "",
        "ollama_run_cmd": f"ollama run hf.co/{repo_id}" if repo_id else "",
        "hf_url": f"https://huggingface.co/{repo_id}" if repo_id else "",
    }


async def search_gguf_models(
    query: str = "",
    gguf_only: bool = True,
    uncensored_only: bool = False,
    sort: str = "downloads",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Recherche des modèles GGUF compatibles Ollama sur l'API publique Hugging Face."""
    valid_sort = sort if sort in ALLOWED_SORTS else "downloads"
    clamped_limit = max(1, min(50, int(limit)))

    effective_query = (query or "").strip()
    if uncensored_only and not any(kw in effective_query.lower() for kw in UNCENSORED_KEYWORDS):
        effective_query = f"{effective_query} uncensored".strip()

    params: dict[str, Any] = {
        "sort": valid_sort,
        "direction": "-1",
        "limit": clamped_limit,
    }
    if effective_query:
        params["search"] = effective_query
    if gguf_only:
        params["filter"] = "gguf"

    headers: dict[str, str] = {"Accept": "application/json"}
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    try:
        async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
            resp = await client.get(HF_API_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()
    except httpx.RequestError as exc:
        raise HFSearchError(
            f"Impossible de joindre l'API Hugging Face : {exc}"
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise HFSearchError(
            f"Erreur API Hugging Face ({exc.response.status_code})."
        ) from exc
    except ValueError as exc:
        raise HFSearchError("Réponse JSON invalide de Hugging Face.") from exc

    if not isinstance(payload, list):
        raise HFSearchError("Format inattendu de la réponse Hugging Face.")

    normalized = [
        normalize_hf_model(item)
        for item in payload
        if isinstance(item, dict) and (item.get("id") or item.get("modelId"))
    ]

    if uncensored_only:
        hinted = [m for m in normalized if m["uncensored_hint"]]
        if hinted:
            return hinted
    return normalized
