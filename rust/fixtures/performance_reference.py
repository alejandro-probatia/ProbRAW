"""Deterministic hardware inputs for the ProbRAW performance policy.

No path or environment setting in this adapter refers to an installed policy.
The CLI comparison covers the host probes, loading and writing config files.
"""
from __future__ import annotations

from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import patch

from probraw import performance as policy


def signature(cpu_count: int, affinity_count: int, memory_bytes: int,
              architecture: str, machine: str, processor: str, cpu_model: str) -> str:
    hardware = policy.HardwareInfo(
        cpu_count=cpu_count,
        affinity_count=affinity_count,
        architecture=architecture,
        machine=machine,
        processor=processor,
        cpu_model=cpu_model,
        total_memory_bytes=None if memory_bytes == -1 else memory_bytes,
        available_memory_bytes=None,
        platform="test",
    )
    return hardware.signature


def recommend(cpu_count: int, affinity_count: int, memory_bytes: int, mode: str,
              environment_mode: str, native: str, opencv: str, batch: str, blas: str) -> dict:
    hardware = policy.HardwareInfo(
        cpu_count=cpu_count,
        affinity_count=affinity_count,
        architecture="64bit",
        machine="x86_64",
        processor="test",
        cpu_model="Synthetic CPU",
        total_memory_bytes=None if memory_bytes == -1 else memory_bytes,
        available_memory_bytes=None,
        platform="test",
    )
    environment = {
        policy.MODE_ENV: environment_mode,
        policy.NATIVE_THREADS_ENV: native,
        policy.OPENCV_THREADS_ENV: opencv,
        policy.BATCH_NATIVE_THREADS_ENV: batch,
        policy.BLAS_THREADS_ENV: blas,
    }
    # Inject only the environment mapping observed by recommend_policy.
    with patch.object(policy, "os", SimpleNamespace(environ=environment)):
        value = policy.recommend_policy(hardware, mode=mode or None)
        return {
            "policy": asdict(value),
            "environment": value.environment(),
        }
