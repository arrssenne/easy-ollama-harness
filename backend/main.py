"""Serveur FastAPI principal pour Easy Ollama Harness (v1.0.0 — Étapes 1 à 4)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import (
    DEFAULT_CONFIG_PATH,
    PROJECT_ROOT,
    load_config,
    resolve_workspace_root,
    save_config,
)
from backend.file_tools import (
    commit_project_write,
    list_project_backups,
    list_project_files,
    preview_project_write,
    read_project_file,
)
from backend.hardware import get_hardware_info
from backend.hf_client import HFSearchError, search_gguf_models
from backend.ollama_client import (
    OllamaAPIError,
    OllamaClient,
    OllamaConnectionError,
    OllamaModelNotFoundError,
    detect_ollama_installation,
)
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
)

FRONTEND_DIR = PROJECT_ROOT / "frontend"

app = FastAPI(title="Easy Ollama Harness", version="1.0.0")


class SettingsUpdateRequest(BaseModel):
    """Mise à jour partielle ou complète de config.json."""

    ollama_base_url: str | None = None
    workspace_root: str | None = None
    num_ctx: int | None = None
    temperature: float | None = None
    keep_alive: str | int | None = None
    port: int | None = None


class UnloadModelRequest(BaseModel):
    """Requête de déchargement d'un modèle en VRAM."""

    model: str = Field(..., min_length=1)


class ChatMessageInput(BaseModel):
    """Message individuel envoyé au chat Ollama."""

    role: str = Field(..., pattern="^(system|user|assistant|tool)$")
    content: str = ""
    images: list[str] | None = None


class ChatRequest(BaseModel):
    """Requête de chat en streaming."""

    model: str = Field(..., min_length=1)
    messages: list[ChatMessageInput] = Field(..., min_length=1)
    project_name: str | None = None
    system_prompt: str | None = None
    allow_file_proposals: bool = False
    num_ctx: int | None = Field(default=None, ge=512, le=2097152)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)


class FileReadRequest(BaseModel):
    """Requête de lecture sécurisée d'un fichier dans files/."""

    path: str = Field(..., min_length=1)


class FileWriteRequest(BaseModel):
    """Requête d'aperçu ou d'écriture sécurisée d'un fichier dans files/."""

    path: str = Field(..., min_length=1)
    content: str = ""


class ProjectCreateRequest(BaseModel):
    """Création d'un dossier projet sous workspace_root."""

    name: str = Field(..., min_length=1, max_length=80)
    description: str = ""
    system_prompt: str = ""
    default_model: str = ""


class ProjectUpdateRequest(BaseModel):
    """Mise à jour partielle d'un projet (project.json)."""

    description: str | None = None
    system_prompt: str | None = None
    default_model: str | None = None


class ChatCreateRequest(BaseModel):
    """Création d'une nouvelle conversation sauvegardée dans un projet."""

    title: str = "Nouvelle conversation"
    model: str = ""


class StoredChatMessage(BaseModel):
    """Message sauvegardé dans chats/<chat_id>.json."""

    role: str = Field(..., pattern="^(system|user|assistant|tool)$")
    content: str = ""
    thinking: str | None = None
    meta: str | None = None
    images: list[str] | None = None


class ChatSaveRequest(BaseModel):
    """Sauvegarde des messages d'une conversation dans un projet."""

    messages: list[StoredChatMessage]
    title: str | None = None
    model: str | None = None


class PullModelRequest(BaseModel):
    """Requête de téléchargement d'un modèle via Ollama /api/pull."""

    model: str = Field(..., min_length=1)


class HFAssistantRequest(BaseModel):
    """Requête du mini-chat conseiller Hugging Face relié au matériel local."""

    model: str = Field(..., min_length=1)
    messages: list[ChatMessageInput] = Field(..., min_length=1)
    search_results: list[dict[str, Any]] | None = None


def _get_config_path(request: Request) -> Path:
    custom = getattr(request.app.state, "config_path", None)
    return Path(custom) if custom else DEFAULT_CONFIG_PATH


def _get_active_config(request: Request) -> dict[str, Any]:
    return load_config(_get_config_path(request), create_if_missing=True)


def _get_ollama_client(request: Request, base_url: str) -> OllamaClient:
    factory = getattr(request.app.state, "ollama_client_factory", None)
    if callable(factory):
        return factory(base_url)
    return OllamaClient(base_url=base_url)


def _get_hf_search_func(request: Request):
    custom = getattr(request.app.state, "hf_search_func", None)
    return custom if callable(custom) else search_gguf_models


def _build_hf_advisor_system_prompt(
    hw_info: dict[str, Any], search_results: list[dict[str, Any]] | None
) -> str:
    """Construit le contexte matériel + résultats HF pour le mini-chat conseiller."""
    ram = hw_info.get("ram") or {}
    gpus = hw_info.get("gpus") or []
    if gpus:
        gpu_lines = [
            f"- GPU #{g.get('index', 0)} : {g.get('name')} | VRAM totale : {g.get('vram_total_gb')} Go | VRAM libre : {g.get('vram_free_gb')} Go"
            for g in gpus
        ]
        gpu_summary = "\n".join(gpu_lines)
    else:
        gpu_summary = "- Aucun GPU dédié détecté (mode CPU uniquement)."

    results_lines: list[str] = []
    if isinstance(search_results, list) and search_results:
        for item in search_results[:10]:
            if not isinstance(item, dict):
                continue
            repo_id = item.get("id") or ""
            if not repo_id:
                continue
            flags = []
            if item.get("is_gguf"):
                flags.append("GGUF")
            if item.get("uncensored_hint"):
                flags.append("indice uncensored")
            flag_txt = ", ".join(flags) if flags else "standard"
            results_lines.append(
                f"- {repo_id} ({flag_txt}, {item.get('downloads', 0)} téléchargements) -> `ollama run hf.co/{repo_id}`"
            )
    results_block = (
        "\n".join(results_lines)
        if results_lines
        else "Aucun résultat Hugging Face affiché pour l'instant."
    )

    return (
        "Tu es un assistant technique spécialisé dans le choix de modèles GGUF sur Hugging Face pour Ollama.\n"
        "Réponds en français de façon claire, précise et honnête sans inventer de benchmarks.\n\n"
        "Matériel local détecté de l'utilisateur :\n"
        f"{gpu_summary}\n"
        f"- RAM système : {ram.get('available_gb', '?')} Go libres / {ram.get('total_gb', '?')} Go total\n"
        f"- Threads CPU : {hw_info.get('cpu_count_logical', '?')}\n\n"
        "Résultats Hugging Face actuellement affichés :\n"
        f"{results_block}\n\n"
        "Consignes :\n"
        "- Recommande une taille de paramètres et une quantification (ex. Q4_K_M, Q5_K_M, Q8_0) compatibles avec sa VRAM/RAM.\n"
        "- Quand tu proposes une requête de recherche Hugging Face, ajoute sur une ligne dédiée : [HF_SEARCH: mots-clés]\n"
        "- Donne la commande exacte `ollama run hf.co/<auteur>/<repo>` quand tu mentionnes un dépôt."
    )


@app.get("/api/health")
async def api_health(request: Request) -> dict[str, Any]:
    """Vérifie l'état du serveur et la disponibilité d'Ollama."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    health = await client.check_health()
    return {
        "status": "ok",
        "ollama_online": health["online"],
        "ollama_version": health.get("version"),
        "ollama_base_url": health["base_url"],
        "error": health.get("error"),
    }


@app.get("/api/hardware")
async def api_hardware() -> dict[str, Any]:
    """Retourne les informations RAM, CPU et GPU/VRAM détectées."""
    return get_hardware_info()


@app.get("/api/settings")
async def api_get_settings(request: Request) -> dict[str, Any]:
    """Lit la configuration locale (config.json) et résout workspace_root."""
    try:
        cfg = _get_active_config(request)
        resolved_ws = resolve_workspace_root(cfg)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **cfg,
        "workspace_root_resolved": str(resolved_ws),
    }


@app.put("/api/settings")
async def api_update_settings(
    payload: SettingsUpdateRequest, request: Request
) -> dict[str, Any]:
    """Valide et sauvegarde les paramètres dans config.json."""
    updates = payload.model_dump(exclude_none=True)
    try:
        cfg = save_config(updates, _get_config_path(request))
        resolved_ws = resolve_workspace_root(cfg)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **cfg,
        "workspace_root_resolved": str(resolved_ws),
    }


@app.get("/api/models")
async def api_list_models(request: Request) -> dict[str, Any]:
    """Liste les modèles installés localement dans Ollama."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    try:
        models = await client.list_models()
    except OllamaConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OllamaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"models": models}


@app.get("/api/models/info")
async def api_model_info(
    request: Request,
    name: str = Query(..., min_length=1, description="Nom complet du modèle Ollama"),
) -> dict[str, Any]:
    """Retourne la fiche d'information (« biographie ») d'un modèle via /api/show."""
    cleaned_name = name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=422, detail="Le paramètre 'name' ne peut pas être vide.")

    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    try:
        return await client.get_model_info(cleaned_name)
    except OllamaModelNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OllamaConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OllamaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/ollama/info")
async def api_ollama_info(request: Request) -> dict[str, Any]:
    """Détecte la version locale d'Ollama (CLI + serveur) et le dossier des modèles."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    health = await client.check_health()
    return detect_ollama_installation(server_health=health)


@app.get("/api/models/running")
async def api_running_models(request: Request) -> dict[str, Any]:
    """Liste les modèles actuellement chargés en mémoire dans Ollama (/api/ps)."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    try:
        running = await client.list_running_models()
    except OllamaConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OllamaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    total_vram_gb = round(sum(float(m.get("size_vram_gb") or 0) for m in running), 2)
    return {
        "running": running,
        "count": len(running),
        "total_vram_gb": total_vram_gb,
    }


@app.post("/api/models/unload")
async def api_unload_model(
    payload: UnloadModelRequest, request: Request
) -> dict[str, Any]:
    """Décharge un modèle de la VRAM (keep_alive=0)."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    try:
        return await client.unload_model(payload.model.strip())
    except OllamaModelNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OllamaConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OllamaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/models/unload-all")
async def api_unload_all_models(request: Request) -> dict[str, Any]:
    """Décharge tous les modèles actifs d'Ollama pour libérer la VRAM (ex. avant ComfyUI)."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    try:
        return await client.unload_all_models()
    except OllamaConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OllamaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/chat")
async def api_chat(payload: ChatRequest, request: Request) -> StreamingResponse:
    """Streame une conversation avec Ollama au format NDJSON, annulable via Stop."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])

    messages = [msg.model_dump(exclude_none=True) for msg in payload.messages]
    sys_prompt = (payload.system_prompt or "").strip()
    if not sys_prompt and payload.project_name:
        try:
            ws = resolve_workspace_root(cfg)
            proj = get_project(ws, payload.project_name)
            sys_prompt = str(proj.get("system_prompt") or "").strip()
        except (ValueError, FileNotFoundError):
            pass

    if payload.allow_file_proposals and payload.project_name:
        file_hint = (
            "Pour proposer la création ou modification d'un fichier dans le dossier du projet, "
            "utilise un bloc :\n```file:chemin/relatif.ext\n<contenu complet>\n```"
        )
        sys_prompt = f"{sys_prompt}\n\n{file_hint}".strip() if sys_prompt else file_hint

    if sys_prompt:
        messages = [{"role": "system", "content": sys_prompt}, *messages]

    options = {
        "num_ctx": payload.num_ctx if payload.num_ctx is not None else cfg["num_ctx"],
        "temperature": (
            payload.temperature
            if payload.temperature is not None
            else cfg["temperature"]
        ),
    }

    async def event_stream() -> AsyncIterator[bytes]:
        async for event in client.chat_stream(
            model=payload.model.strip(),
            messages=messages,
            options=options,
            keep_alive=cfg["keep_alive"],
            is_disconnected=request.is_disconnected,
        ):
            line = json.dumps(event, ensure_ascii=False) + "\n"
            yield line.encode("utf-8")

    return StreamingResponse(
        event_stream(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/projects")
async def api_list_projects(request: Request) -> dict[str, Any]:
    """Liste tous les projets présents dans workspace_root."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    return {
        "projects": list_projects(ws),
        "workspace_root": str(ws),
    }


@app.post("/api/projects", status_code=status.HTTP_201_CREATED)
async def api_create_project(
    payload: ProjectCreateRequest, request: Request
) -> dict[str, Any]:
    """Crée un nouveau dossier projet sous workspace_root."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return create_project(
            ws,
            name=payload.name,
            description=payload.description,
            system_prompt=payload.system_prompt,
            default_model=payload.default_model,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{name}")
async def api_get_project(name: str, request: Request) -> dict[str, Any]:
    """Retourne les détails d'un projet existant."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return get_project(ws, name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.put("/api/projects/{name}")
async def api_update_project(
    name: str, payload: ProjectUpdateRequest, request: Request
) -> dict[str, Any]:
    """Met à jour project.json (description, system_prompt, default_model)."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return update_project(
            ws,
            name=name,
            description=payload.description,
            system_prompt=payload.system_prompt,
            default_model=payload.default_model,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{name}/chats")
async def api_list_project_chats(name: str, request: Request) -> dict[str, Any]:
    """Liste les conversations sauvegardées d'un projet."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return {"chats": list_chats(ws, name)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/projects/{name}/chats", status_code=status.HTTP_201_CREATED)
async def api_create_project_chat(
    name: str, payload: ChatCreateRequest, request: Request
) -> dict[str, Any]:
    """Crée une nouvelle conversation JSON dans un projet."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return create_chat(ws, name, title=payload.title, model=payload.model)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{name}/chats/{chat_id}")
async def api_get_project_chat(
    name: str, chat_id: str, request: Request
) -> dict[str, Any]:
    """Lit une conversation sauvegardée d'un projet."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return get_chat(ws, name, chat_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.put("/api/projects/{name}/chats/{chat_id}")
async def api_save_project_chat(
    name: str, chat_id: str, payload: ChatSaveRequest, request: Request
) -> dict[str, Any]:
    """Enregistre les messages d'une conversation dans un projet."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        messages = [msg.model_dump(exclude_none=True) for msg in payload.messages]
        return save_chat(
            ws,
            name,
            chat_id,
            messages=messages,
            title=payload.title,
            model=payload.model,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete("/api/projects/{name}/chats/{chat_id}")
async def api_delete_project_chat(
    name: str, chat_id: str, request: Request
) -> dict[str, Any]:
    """Supprime une conversation sauvegardée d'un projet."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        return delete_chat(ws, name, chat_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{name}/files")
async def api_list_project_files(name: str, request: Request) -> dict[str, Any]:
    """Liste les fichiers du dossier files/ et les sauvegardes .backups/ d'un projet."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        proj = get_project(ws, name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    proj_dir = Path(proj["path"])
    return {
        "files": list_project_files(proj_dir),
        "backups": list_project_backups(proj_dir),
    }


@app.post("/api/projects/{name}/files/read")
async def api_read_project_file(
    name: str, payload: FileReadRequest, request: Request
) -> dict[str, Any]:
    """Lit un fichier texte dans <projet>/files/ de façon sécurisée."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        proj = get_project(ws, name)
        return read_project_file(Path(proj["path"]), payload.path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/projects/{name}/files/preview-write")
async def api_preview_project_write(
    name: str, payload: FileWriteRequest, request: Request
) -> dict[str, Any]:
    """Calcule l'aperçu et le diff unifié avant écriture dans <projet>/files/."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        proj = get_project(ws, name)
        return preview_project_write(Path(proj["path"]), payload.path, payload.content)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/projects/{name}/files/commit-write")
async def api_commit_project_write(
    name: str, payload: FileWriteRequest, request: Request
) -> dict[str, Any]:
    """Sauvegarde l'existant dans .backups/ puis écrit atomiquement dans <projet>/files/."""
    cfg = _get_active_config(request)
    ws = resolve_workspace_root(cfg)
    try:
        proj = get_project(ws, name)
        return commit_project_write(Path(proj["path"]), payload.path, payload.content)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/hf/search")
async def api_hf_search(
    request: Request,
    q: str = Query(default="", description="Mots-clés de recherche"),
    gguf_only: bool = Query(default=True),
    uncensored_only: bool = Query(default=False),
    sort: str = Query(default="downloads"),
    limit: int = Query(default=20, ge=1, le=50),
) -> dict[str, Any]:
    """Recherche des modèles GGUF sur l'API publique Hugging Face."""
    search_fn = _get_hf_search_func(request)
    try:
        models = await search_fn(
            query=q,
            gguf_only=gguf_only,
            uncensored_only=uncensored_only,
            sort=sort,
            limit=limit,
        )
    except HFSearchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "models": models,
        "count": len(models),
    }


@app.post("/api/hf/assistant")
async def api_hf_assistant(
    payload: HFAssistantRequest, request: Request
) -> StreamingResponse:
    """Mini-chat conseiller Hugging Face informé du matériel local (RAM/VRAM)."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])
    hw_info = get_hardware_info()
    sys_prompt = _build_hf_advisor_system_prompt(hw_info, payload.search_results)

    messages = [msg.model_dump(exclude_none=True) for msg in payload.messages]
    messages = [{"role": "system", "content": sys_prompt}, *messages]
    options = {
        "num_ctx": cfg["num_ctx"],
        "temperature": cfg["temperature"],
    }

    async def event_stream() -> AsyncIterator[bytes]:
        async for event in client.chat_stream(
            model=payload.model.strip(),
            messages=messages,
            options=options,
            keep_alive=cfg["keep_alive"],
            is_disconnected=request.is_disconnected,
        ):
            yield (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")

    return StreamingResponse(
        event_stream(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/models/pull")
async def api_pull_model(
    payload: PullModelRequest, request: Request
) -> StreamingResponse:
    """Télécharge un modèle Ollama (ou hf.co/...) en streaming NDJSON via /api/pull."""
    cfg = _get_active_config(request)
    client = _get_ollama_client(request, cfg["ollama_base_url"])

    async def event_stream() -> AsyncIterator[bytes]:
        async for event in client.pull_model_stream(
            model=payload.model.strip(),
            is_disconnected=request.is_disconnected,
        ):
            yield (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")

    return StreamingResponse(
        event_stream(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/")
async def serve_index() -> FileResponse:
    """Sert la page principale du harnais web."""
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="frontend/index.html introuvable.")
    return FileResponse(index_path)


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
