"""Détection du matériel local (RAM via psutil, GPU/VRAM via nvidia-smi / rocm-smi / Apple Silicon)."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from typing import Any

import psutil


def _subprocess_kwargs() -> dict[str, Any]:
    """Retourne les options subprocess adaptées à l'OS (sans fenêtre console sous Windows)."""
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "timeout": 3,
        "check": False,
    }
    if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return kwargs


def _parse_optional_mib(raw: str) -> int | None:
    """Convertit une valeur MiB retournée par nvidia-smi en entier, ou None si N/A."""
    cleaned = raw.strip()
    if not cleaned or cleaned.upper() in {"[N/A]", "N/A", "[NOT SUPPORTED]", "NONE"}:
        return None
    cleaned = cleaned.replace("MiB", "").strip()
    try:
        return int(round(float(cleaned)))
    except ValueError:
        return None


def _mb_to_gb(mb: int | None) -> float | None:
    """Convertit des MiB en GiB arrondis à 2 décimales."""
    if mb is None:
        return None
    return round(mb / 1024.0, 2)


def _detect_nvidia_gpus() -> tuple[list[dict[str, Any]], list[str]]:
    """Détecte les GPU NVIDIA via nvidia-smi."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return [], []

    warnings: list[str] = []
    try:
        proc = subprocess.run(
            [
                nvidia_smi,
                "--query-gpu=name,memory.total,memory.free,memory.used",
                "--format=csv,noheader,nounits",
            ],
            **_subprocess_kwargs(),
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return [], [f"Échec de nvidia-smi : {exc}"]

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        return [], [f"nvidia-smi a retourné le code {proc.returncode}: {err}" if err else f"nvidia-smi a échoué (code {proc.returncode})."]

    gpus: list[dict[str, Any]] = []
    for idx, line in enumerate(proc.stdout.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        parts = [part.strip() for part in stripped.split(",")]
        if len(parts) < 4:
            warnings.append(f"Ligne nvidia-smi ignorée (format inattendu) : {stripped}")
            continue

        name, raw_total, raw_free, raw_used = parts[0], parts[1], parts[2], parts[3]
        total_mb = _parse_optional_mib(raw_total)
        free_mb = _parse_optional_mib(raw_free)
        used_mb = _parse_optional_mib(raw_used)
        if used_mb is None and total_mb is not None and free_mb is not None:
            used_mb = max(0, total_mb - free_mb)

        gpus.append(
            {
                "index": idx,
                "name": name or f"NVIDIA GPU #{idx}",
                "vendor": "nvidia",
                "vram_total_mb": total_mb,
                "vram_free_mb": free_mb,
                "vram_used_mb": used_mb,
                "vram_total_gb": _mb_to_gb(total_mb),
                "vram_free_gb": _mb_to_gb(free_mb),
                "vram_used_gb": _mb_to_gb(used_mb),
                "unified_memory": False,
            }
        )
    return gpus, warnings


def _detect_amd_gpus() -> tuple[list[dict[str, Any]], list[str]]:
    """Détecte les GPU AMD sous Linux/ROCm via rocm-smi --json."""
    rocm_smi = shutil.which("rocm-smi")
    if not rocm_smi:
        return [], []

    try:
        proc = subprocess.run(
            [rocm_smi, "--showproductname", "--showmeminfo", "vram", "--json"],
            **_subprocess_kwargs(),
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return [], [f"Échec de rocm-smi : {exc}"]

    if proc.returncode != 0 or not proc.stdout.strip():
        return [], ["rocm-smi n'a pas retourné d'informations exploitables."]

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return [], ["Sortie JSON de rocm-smi illisible."]

    gpus: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        for idx, (card_key, card_data) in enumerate(sorted(payload.items())):
            if not isinstance(card_data, dict):
                continue
            name = (
                card_data.get("Card Series")
                or card_data.get("Card model")
                or card_data.get("Market Name")
                or card_key
            )
            total_bytes = card_data.get("VRAM Total Memory (B)")
            used_bytes = card_data.get("VRAM Total Used Memory (B)")
            total_mb = int(total_bytes) // (1024 * 1024) if str(total_bytes).isdigit() else None
            used_mb = int(used_bytes) // (1024 * 1024) if str(used_bytes).isdigit() else None
            free_mb = (
                max(0, total_mb - used_mb)
                if total_mb is not None and used_mb is not None
                else None
            )
            gpus.append(
                {
                    "index": idx,
                    "name": str(name),
                    "vendor": "amd",
                    "vram_total_mb": total_mb,
                    "vram_free_mb": free_mb,
                    "vram_used_mb": used_mb,
                    "vram_total_gb": _mb_to_gb(total_mb),
                    "vram_free_gb": _mb_to_gb(free_mb),
                    "vram_used_gb": _mb_to_gb(used_mb),
                    "unified_memory": False,
                }
            )
    return gpus, []


def _detect_apple_silicon(ram_info: dict[str, Any]) -> list[dict[str, Any]]:
    """Retourne la mémoire unifiée sur macOS Apple Silicon."""
    if sys.platform == "darwin" and platform.machine().lower() == "arm64":
        total_mb = ram_info["total_mb"]
        free_mb = ram_info["available_mb"]
        used_mb = ram_info["used_mb"]
        return [
            {
                "index": 0,
                "name": f"Apple Silicon ({platform.processor() or 'Unified Memory'})",
                "vendor": "apple",
                "vram_total_mb": total_mb,
                "vram_free_mb": free_mb,
                "vram_used_mb": used_mb,
                "vram_total_gb": _mb_to_gb(total_mb),
                "vram_free_gb": _mb_to_gb(free_mb),
                "vram_used_gb": _mb_to_gb(used_mb),
                "unified_memory": True,
            }
        ]
    return []


def get_hardware_info() -> dict[str, Any]:
    """Retourne l'état complet du matériel (RAM, CPU et GPU/VRAM)."""
    vm = psutil.virtual_memory()
    total_mb = int(vm.total // (1024 * 1024))
    available_mb = int(vm.available // (1024 * 1024))
    used_mb = int((vm.total - vm.available) // (1024 * 1024))

    ram_info = {
        "total_mb": total_mb,
        "available_mb": available_mb,
        "used_mb": used_mb,
        "total_gb": round(vm.total / (1024 ** 3), 2),
        "available_gb": round(vm.available / (1024 ** 3), 2),
        "used_gb": round((vm.total - vm.available) / (1024 ** 3), 2),
        "percent_used": round(float(vm.percent), 1),
    }

    warnings: list[str] = []
    gpus, nvidia_warnings = _detect_nvidia_gpus()
    warnings.extend(nvidia_warnings)
    source = "nvidia-smi" if gpus else "none"

    if not gpus:
        amd_gpus, amd_warnings = _detect_amd_gpus()
        warnings.extend(amd_warnings)
        if amd_gpus:
            gpus = amd_gpus
            source = "rocm-smi"

    if not gpus:
        apple_gpus = _detect_apple_silicon(ram_info)
        if apple_gpus:
            gpus = apple_gpus
            source = "apple-silicon"

    if not gpus:
        warnings.append(
            "Aucun GPU dédié détecté via nvidia-smi/rocm-smi : mode CPU ou détection indisponible."
        )

    return {
        "platform": platform.platform(),
        "os": os.name,
        "cpu_count_logical": os.cpu_count() or 1,
        "ram": ram_info,
        "gpus": gpus,
        "gpu_detection_source": source,
        "warnings": warnings,
    }
