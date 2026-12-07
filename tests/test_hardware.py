"""Tests de détection matériel (RAM + GPU/VRAM avec mocks multi-plateformes)."""

from __future__ import annotations

import subprocess

from backend import hardware


def test_get_hardware_info_nvidia_single_and_multi_gpu(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: "nvidia-smi" if name == "nvidia-smi" else None)

    fake_stdout = (
        "NVIDIA GeForce RTX 4060 Ti, 16380, 12000, 4380\n"
        "NVIDIA GeForce RTX 3060, 12288, [N/A], [N/A]\n"
    )

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 0, stdout=fake_stdout, stderr="")

    monkeypatch.setattr(hardware.subprocess, "run", fake_run)

    info = hardware.get_hardware_info()
    assert info["ram"]["total_mb"] > 0
    assert info["ram"]["available_mb"] > 0
    assert info["gpu_detection_source"] == "nvidia-smi"
    assert len(info["gpus"]) == 2

    gpu0 = info["gpus"][0]
    assert gpu0["name"] == "NVIDIA GeForce RTX 4060 Ti"
    assert gpu0["vram_total_mb"] == 16380
    assert gpu0["vram_free_mb"] == 12000
    assert gpu0["vram_used_mb"] == 4380

    gpu1 = info["gpus"][1]
    assert gpu1["vram_total_mb"] == 12288
    assert gpu1["vram_free_mb"] is None
    assert gpu1["vram_used_mb"] is None


def test_get_hardware_info_cpu_fallback(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: None)
    monkeypatch.setattr(hardware.sys, "platform", "win32")

    info = hardware.get_hardware_info()
    assert info["gpus"] == []
    assert info["gpu_detection_source"] == "none"
    assert any("Aucun GPU dédié" in w for w in info["warnings"])


def test_get_hardware_info_apple_silicon(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: None)
    monkeypatch.setattr(hardware.sys, "platform", "darwin")
    monkeypatch.setattr(hardware.platform, "machine", lambda: "arm64")

    info = hardware.get_hardware_info()
    assert info["gpu_detection_source"] == "apple-silicon"
    assert len(info["gpus"]) == 1
    assert info["gpus"][0]["unified_memory"] is True
