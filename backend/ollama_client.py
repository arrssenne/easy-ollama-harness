"""Client asynchrone Ollama (HTTPX) : santé, modèles, biographie (/api/show) et streaming annulable."""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx

UNCENSORED_KEYWORDS = (
    "abliterated",
    "uncensored",
    "heretic",
    "obliterated",
    "lorablated",
    "dolphin",
    "josiefied",
    "unfiltered",
    "lexi",
)

VISION_FAMILY_HINTS = ("clip", "mllama", "qwen2vl", "qwen2.5vl", "qwen3vl", "llava", "vision")


class OllamaError(Exception):
    """Erreur générique liée à Ollama."""


class OllamaConnectionError(OllamaError):
    """Ollama est injoignable."""


class OllamaModelNotFoundError(OllamaError):
    """Le modèle demandé est introuvable dans Ollama."""


class OllamaAPIError(OllamaError):
    """Ollama a retourné une erreur applicative."""


def strip_data_url_prefix(image_b64: str) -> str:
    """Retire un éventuel préfixe 'data:image/...;base64,' pour l'API Ollama."""
    if not isinstance(image_b64, str):
        return ""
    cleaned = image_b64.strip()
    if cleaned.startswith("data:") and "," in cleaned:
        _, payload = cleaned.split(",", 1)
        return payload.strip()
    return cleaned


def _format_parameter_count(count: Any) -> str:
    """Formate un nombre brut de paramètres (ex: 8030261248 -> '8.0B')."""
    try:
        num = float(count)
    except (TypeError, ValueError):
        return "inconnu"
    if num >= 1e9:
        return f"{num / 1e9:.1f}B"
    if num >= 1e6:
        return f"{num / 1e6:.0f}M"
    return str(int(num))


def parse_model_bio(model_name: str, show_data: dict[str, Any]) -> dict[str, Any]:
    """Construit une fiche structurée (« biographie ») à partir de la réponse /api/show."""
    details = show_data.get("details") or {}
    model_info = show_data.get("model_info") or {}
    capabilities_raw = show_data.get("capabilities") or []
    modelfile = str(show_data.get("modelfile") or "")
    parameters = str(show_data.get("parameters") or "")
    system_prompt = str(show_data.get("system") or "")
    template = str(show_data.get("template") or "")

    caps_lower = {str(cap).strip().lower() for cap in capabilities_raw if cap}
    architecture = str(
        model_info.get("general.architecture")
        or details.get("family")
        or "inconnue"
    )

    families_raw = details.get("families") or []
    families = [str(f) for f in families_raw if f] if isinstance(families_raw, list) else []
    if not families and details.get("family"):
        families = [str(details["family"])]

    parameter_size = str(details.get("parameter_size") or "").strip()
    if not parameter_size and "general.parameter_count" in model_info:
        parameter_size = _format_parameter_count(model_info["general.parameter_count"])
    if not parameter_size:
        parameter_size = "inconnu"

    quantization = str(details.get("quantization_level") or "").strip() or "inconnue"

    # Recherche du context_length dans model_info (<arch>.context_length)
    context_length: int | None = None
    preferred_ctx_key = f"{architecture}.context_length"
    if preferred_ctx_key in model_info:
        try:
            val = int(model_info[preferred_ctx_key])
            if val > 0:
                context_length = val
        except (TypeError, ValueError):
            pass

    if context_length is None:
        for key, value in model_info.items():
            if str(key).endswith(".context_length"):
                try:
                    val = int(value)
                    if val > 0:
                        context_length = val
                        break
                except (TypeError, ValueError):
                    continue

    default_num_ctx: int | None = None
    ctx_match = re.search(r"(?m)^\s*num_ctx\s+(\d+)\b", parameters)
    if ctx_match:
        default_num_ctx = int(ctx_match.group(1))

    # Capacités : Vision, Tool calling, Thinking
    model_info_keys_lower = [str(k).lower() for k in model_info]
    families_lower = [f.lower() for f in families]
    has_vision = (
        "vision" in caps_lower
        or any(".vision." in k or "projector" in k or "clip" in k for k in model_info_keys_lower)
        or any(any(hint in fam for hint in VISION_FAMILY_HINTS) for fam in families_lower)
    )
    has_tools = (
        "tools" in caps_lower
        or ".Tools" in template
        or "<tool_call>" in template
    )
    has_thinking = (
        "thinking" in caps_lower
        or "<think>" in template.lower()
        or any(hint in model_name.lower() for hint in ("deepseek-r1", "qwq", "gpt-oss", "thinking"))
    )

    # Indice heuristique uncensored / abliterated
    search_blob = "\n".join([model_name, modelfile, system_prompt]).lower()
    matched_terms = [kw for kw in UNCENSORED_KEYWORDS if kw in search_blob]
    uncensored_hint = {
        "detected": len(matched_terms) > 0,
        "matched_terms": matched_terms,
        "note": (
            "Indice heuristique détecté dans les métadonnées locales (non garanti)."
            if matched_terms
            else "Aucun indice uncensored/abliterated détecté dans les métadonnées locales."
        ),
    }

    # Génération d'un résumé lisible
    modality_label = "multimodal (Vision + Texte)" if has_vision else "texte seul"
    parts = [
        f"Modèle {modality_label} de famille {architecture}",
        f"({parameter_size}, quantification {quantization})"
        if quantization != "inconnue"
        else f"({parameter_size})",
    ]
    if context_length:
        parts.append(f"avec une fenêtre maximale de {context_length:,} tokens".replace(",", " "))
    summary = " ".join(parts) + "."

    extra_traits: list[str] = []
    if has_tools:
        extra_traits.append("supporte le tool calling")
    if has_thinking:
        extra_traits.append("mode raisonnement (thinking)")
    if matched_terms:
        extra_traits.append(f"indice uncensored/abliterated ({', '.join(matched_terms)})")
    if extra_traits:
        summary += " Particularités : " + ", ".join(extra_traits) + "."

    stripped_sys = system_prompt.strip()
    if len(stripped_sys) > 300:
        system_prompt_preview = stripped_sys[:297] + "..."
    else:
        system_prompt_preview = stripped_sys

    return {
        "name": model_name,
        "architecture": architecture,
        "families": families,
        "parameter_size": parameter_size,
        "quantization": quantization,
        "context_length": context_length,
        "default_num_ctx": default_num_ctx,
        "capabilities": {
            "vision": has_vision,
            "tools": has_tools,
            "thinking": has_thinking,
            "raw": sorted(caps_lower),
        },
        "uncensored_hint": uncensored_hint,
        "summary": summary,
        "system_prompt_preview": system_prompt_preview,
        "license": str(show_data.get("license") or "").strip()[:300],
    }


def _normalize_messages_for_ollama(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nettoie les messages et retire le préfixe data:image/...;base64, des images."""
    normalized: list[dict[str, Any]] = []
    for msg in messages:
        role = str(msg.get("role") or "user")
        content = str(msg.get("content") or "")
        item: dict[str, Any] = {"role": role, "content": content}
        images = msg.get("images")
        if isinstance(images, list) and images:
            cleaned_images = [strip_data_url_prefix(img) for img in images if isinstance(img, str) and img.strip()]
            if cleaned_images:
                item["images"] = cleaned_images
        normalized.append(item)
    return normalized


_OLLAMA_VERSION_RE = re.compile(
    r"(?:ollama|client)\s+version\s+is\s+([0-9A-Za-z._+-]+)", re.IGNORECASE
)


def parse_ollama_cli_version(output: str) -> str | None:
    """Extrait la version depuis la sortie de `ollama --version` (serveur actif ou arrêté)."""
    if not isinstance(output, str) or not output.strip():
        return None
    match = _OLLAMA_VERSION_RE.search(output)
    return match.group(1) if match else None


def _read_windows_env_var(var_name: str) -> tuple[str | None, str | None]:
    """Lit une variable d'environnement Windows dans HKCU puis HKLM si absente du processus."""
    if sys.platform != "win32":
        return None, None
    try:
        import winreg
    except ImportError:
        return None, None

    locations = (
        (winreg.HKEY_CURRENT_USER, r"Environment", "winreg:HKCU"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
            "winreg:HKLM",
        ),
    )
    for root, subkey, source_label in locations:
        try:
            with winreg.OpenKey(root, subkey) as key:
                value, _ = winreg.QueryValueEx(key, var_name)
                if isinstance(value, str) and value.strip():
                    return os.path.expandvars(value.strip()), source_label
        except OSError:
            continue
    return None, None


def _dir_size_gb(directory: Path) -> float | None:
    """Somme la taille des fichiers directs d'un dossier (ex. blobs) en GiB."""
    if not directory.is_dir():
        return None
    total = 0
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                try:
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
    except OSError:
        return None
    return round(total / (1024 ** 3), 2)


def _disk_free_gb(target: Path) -> float | None:
    """Retourne l'espace libre en GiB sur le volume contenant target (ou son parent existant)."""
    probe = target
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    if not probe.exists():
        return None
    try:
        usage = shutil.disk_usage(probe)
        return round(usage.free / (1024 ** 3), 2)
    except OSError:
        return None


def detect_ollama_installation(
    server_health: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Détecte le binaire Ollama, sa version CLI et l'emplacement actif des modèles."""
    cli_path = shutil.which("ollama")
    cli_version: str | None = None
    if cli_path:
        kwargs: dict[str, Any] = {
            "capture_output": True,
            "text": True,
            "timeout": 3,
            "check": False,
        }
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            proc = subprocess.run([cli_path, "--version"], **kwargs)
            cli_version = parse_ollama_cli_version(
                f"{proc.stdout or ''}\n{proc.stderr or ''}"
            )
        except (subprocess.TimeoutExpired, OSError):
            cli_version = None

    default_dir = Path.home() / ".ollama" / "models"
    env_models = os.environ.get("OLLAMA_MODELS", "").strip()
    if env_models:
        models_dir = Path(os.path.expandvars(env_models)).expanduser()
        models_dir_source = "env:OLLAMA_MODELS"
    else:
        reg_val, reg_source = _read_windows_env_var("OLLAMA_MODELS")
        if reg_val and reg_source:
            models_dir = Path(reg_val).expanduser()
            models_dir_source = reg_source
        elif sys.platform.startswith("linux") and Path("/usr/share/ollama/.ollama/models").exists():
            models_dir = Path("/usr/share/ollama/.ollama/models")
            models_dir_source = "default:linux-service"
        else:
            models_dir = default_dir
            models_dir_source = "default"

    blobs_dir = models_dir / "blobs"
    health = server_health or {}

    return {
        "cli_found": bool(cli_path),
        "cli_path": cli_path,
        "cli_version": cli_version,
        "server_online": bool(health.get("online", False)),
        "server_version": health.get("version"),
        "server_base_url": health.get("base_url"),
        "models_dir": str(models_dir),
        "models_dir_source": models_dir_source,
        "models_dir_exists": models_dir.is_dir(),
        "models_blobs_gb": _dir_size_gb(blobs_dir),
        "models_dir_free_gb": _disk_free_gb(models_dir),
        "default_models_dir": str(default_dir),
        "default_models_dir_exists": default_dir.is_dir(),
        "ollama_host_env": os.environ.get("OLLAMA_HOST") or None,
    }


class OllamaClient:
    """Client asynchrone léger autour de l'API REST officielle d'Ollama."""

    def __init__(self, base_url: str = "http://127.0.0.1:11434") -> None:
        self.base_url = base_url.rstrip("/")

    async def check_health(self) -> dict[str, Any]:
        """Vérifie si Ollama répond via GET /api/version."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=3.0) as client:
                resp = await client.get("/api/version")
                resp.raise_for_status()
                data = resp.json()
                return {
                    "online": True,
                    "version": data.get("version"),
                    "base_url": self.base_url,
                    "error": None,
                }
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            return {
                "online": False,
                "version": None,
                "base_url": self.base_url,
                "error": str(exc),
            }

    async def list_models(self) -> list[dict[str, Any]]:
        """Retourne la liste des modèles locaux via GET /api/tags."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=10.0) as client:
                resp = await client.get("/api/tags")
                resp.raise_for_status()
                payload = resp.json()
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Impossible de joindre Ollama sur {self.base_url} : {exc}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaAPIError(
                f"Erreur Ollama ({exc.response.status_code}) lors de /api/tags."
            ) from exc

        models: list[dict[str, Any]] = []
        for item in payload.get("models") or []:
            size_bytes = int(item.get("size") or 0)
            details = item.get("details") or {}
            models.append(
                {
                    "name": item.get("name") or item.get("model") or "",
                    "size_bytes": size_bytes,
                    "size_gb": round(size_bytes / (1024 ** 3), 2),
                    "modified_at": item.get("modified_at"),
                    "digest": item.get("digest"),
                    "family": details.get("family"),
                    "parameter_size": details.get("parameter_size"),
                    "quantization_level": details.get("quantization_level"),
                }
            )
        models.sort(key=lambda m: m["name"].lower())
        return models

    async def get_model_info(self, model_name: str) -> dict[str, Any]:
        """Interroge POST /api/show et retourne la fiche biographie du modèle."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=15.0) as client:
                resp = await client.post("/api/show", json={"model": model_name})
                if resp.status_code == 404:
                    raise OllamaModelNotFoundError(
                        f"Modèle '{model_name}' introuvable dans Ollama."
                    )
                resp.raise_for_status()
                show_data = resp.json()
        except OllamaModelNotFoundError:
            raise
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Impossible de joindre Ollama sur {self.base_url} : {exc}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text
            if exc.response.status_code == 400 and "not found" in detail.lower():
                raise OllamaModelNotFoundError(
                    f"Modèle '{model_name}' introuvable dans Ollama."
                ) from exc
            raise OllamaAPIError(
                f"Erreur Ollama ({exc.response.status_code}) sur /api/show : {detail}"
            ) from exc

        return parse_model_bio(model_name, show_data)

    async def list_running_models(self) -> list[dict[str, Any]]:
        """Retourne les modèles actuellement chargés en mémoire via GET /api/ps."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=5.0) as client:
                resp = await client.get("/api/ps")
                resp.raise_for_status()
                payload = resp.json()
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Impossible de joindre Ollama sur {self.base_url} : {exc}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaAPIError(
                f"Erreur Ollama ({exc.response.status_code}) lors de /api/ps."
            ) from exc

        running: list[dict[str, Any]] = []
        for item in payload.get("models") or []:
            size_bytes = int(item.get("size") or 0)
            vram_bytes = int(item.get("size_vram") or 0)
            running.append(
                {
                    "name": item.get("name") or item.get("model") or "",
                    "size_bytes": size_bytes,
                    "size_gb": round(size_bytes / (1024 ** 3), 2),
                    "size_vram_bytes": vram_bytes,
                    "size_vram_gb": round(vram_bytes / (1024 ** 3), 2),
                    "expires_at": item.get("expires_at"),
                }
            )
        return running

    async def unload_model(self, model_name: str) -> dict[str, Any]:
        """Décharge un modèle de la VRAM via keep_alive=0 (chat puis fallback generate)."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=10.0) as client:
                resp = await client.post(
                    "/api/chat",
                    json={"model": model_name, "messages": [], "keep_alive": 0},
                )
                if resp.status_code == 400:
                    resp = await client.post(
                        "/api/generate",
                        json={"model": model_name, "keep_alive": 0},
                    )
                if resp.status_code == 404:
                    raise OllamaModelNotFoundError(
                        f"Modèle '{model_name}' introuvable dans Ollama."
                    )
                resp.raise_for_status()
                return {"unloaded": True, "model": model_name}
        except OllamaModelNotFoundError:
            raise
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Impossible de joindre Ollama sur {self.base_url} : {exc}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaAPIError(
                f"Erreur Ollama ({exc.response.status_code}) lors du déchargement."
            ) from exc

    async def unload_all_models(self) -> dict[str, Any]:
        """Décharge tous les modèles actuellement chargés dans Ollama (libère la VRAM)."""
        running = await self.list_running_models()
        if not running:
            return {
                "unloaded_models": [],
                "failed_models": [],
                "count": 0,
                "already_empty": True,
            }

        unloaded_models: list[str] = []
        failed_models: list[dict[str, str]] = []
        for item in running:
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            try:
                await self.unload_model(name)
                unloaded_models.append(name)
            except OllamaError as exc:
                failed_models.append({"model": name, "error": str(exc)})

        return {
            "unloaded_models": unloaded_models,
            "failed_models": failed_models,
            "count": len(unloaded_models),
            "already_empty": False,
        }

    async def chat_stream(
        self,
        model: str,
        messages: list[dict[str, Any]],
        options: dict[str, Any] | None = None,
        keep_alive: str | int = "5m",
        is_disconnected: Callable[[], Awaitable[bool]] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Streame la réponse d'Ollama /api/chat en événements NDJSON et s'interrompt si le client coupe."""
        payload: dict[str, Any] = {
            "model": model,
            "messages": _normalize_messages_for_ollama(messages),
            "stream": True,
            "keep_alive": keep_alive,
        }
        if options:
            payload["options"] = options

        timeout = httpx.Timeout(connect=10.0, read=None, write=30.0, pool=10.0)
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=timeout) as client:
                async with client.stream("POST", "/api/chat", json=payload) as resp:
                    if resp.status_code == 404:
                        yield {
                            "type": "error",
                            "detail": f"Modèle '{model}' introuvable dans Ollama.",
                        }
                        return
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        yield {
                            "type": "error",
                            "detail": f"Erreur Ollama ({resp.status_code}) : {body.decode('utf-8', errors='replace')}",
                        }
                        return

                    async for line in resp.aiter_lines():
                        if is_disconnected and await is_disconnected():
                            break
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        if chunk.get("error"):
                            yield {"type": "error", "detail": str(chunk["error"])}
                            return

                        message = chunk.get("message") or {}
                        content = str(message.get("content") or "")
                        thinking = str(message.get("thinking") or "")
                        if content or thinking:
                            yield {
                                "type": "token",
                                "content": content,
                                "thinking": thinking,
                            }

                        if chunk.get("done"):
                            eval_count = int(chunk.get("eval_count") or 0)
                            eval_duration_ns = int(chunk.get("eval_duration") or 0)
                            total_duration_ns = int(chunk.get("total_duration") or 0)
                            prompt_eval_count = int(chunk.get("prompt_eval_count") or 0)
                            tokens_per_sec = (
                                round(eval_count / (eval_duration_ns / 1e9), 2)
                                if eval_count > 0 and eval_duration_ns > 0
                                else None
                            )
                            yield {
                                "type": "done",
                                "eval_count": eval_count,
                                "prompt_eval_count": prompt_eval_count,
                                "total_duration_ms": round(total_duration_ns / 1e6, 1)
                                if total_duration_ns
                                else None,
                                "tokens_per_sec": tokens_per_sec,
                            }
                            return
        except asyncio.CancelledError:
            return
        except httpx.RequestError as exc:
            yield {
                "type": "error",
                "detail": f"Connexion à Ollama interrompue ({self.base_url}) : {exc}",
            }

    async def pull_model_stream(
        self,
        model: str,
        is_disconnected: Callable[[], Awaitable[bool]] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Streame la progression de téléchargement Ollama POST /api/pull en NDJSON."""
        cleaned_model = model.strip()
        payload = {"model": cleaned_model, "stream": True}
        timeout = httpx.Timeout(connect=10.0, read=None, write=30.0, pool=10.0)
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=timeout) as client:
                async with client.stream("POST", "/api/pull", json=payload) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        yield {
                            "type": "error",
                            "detail": f"Erreur Ollama ({resp.status_code}) : {body.decode('utf-8', errors='replace')}",
                        }
                        return

                    async for line in resp.aiter_lines():
                        if is_disconnected and await is_disconnected():
                            break
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        if chunk.get("error"):
                            yield {"type": "error", "detail": str(chunk["error"])}
                            return

                        status_txt = str(chunk.get("status") or "")
                        completed = chunk.get("completed")
                        total = chunk.get("total")
                        percent: float | None = None
                        if isinstance(completed, int) and isinstance(total, int) and total > 0:
                            percent = round((completed / total) * 100.0, 1)

                        yield {
                            "type": "progress",
                            "status": status_txt,
                            "completed": completed,
                            "total": total,
                            "percent": percent,
                        }

                        if status_txt.lower() == "success":
                            yield {"type": "done", "model": cleaned_model}
                            return
        except asyncio.CancelledError:
            return
        except httpx.RequestError as exc:
            yield {
                "type": "error",
                "detail": f"Connexion à Ollama interrompue ({self.base_url}) : {exc}",
            }
