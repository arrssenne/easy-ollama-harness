"""Module Hugging Face (prévu pour l'Étape 4 — recherche GGUF et compatibilité Ollama)."""

from __future__ import annotations

from typing import Any


async def search_gguf_models(
    query: str = "", sort: str = "downloads", limit: int = 20
) -> list[dict[str, Any]]:
    """Recherche des modèles GGUF sur l'API publique Hugging Face (implémentation à l'Étape 4)."""
    raise NotImplementedError("Étape 4 non encore implémentée — voir AGENTS.md")
