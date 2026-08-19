from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .paths import AppPaths
from .settings import ModelSpec, Settings


def total_memory_gb() -> float:
    if sys.platform == "win32":

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(MemoryStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.ullTotalPhys / (1024**3)

    if hasattr(os, "sysconf"):
        try:
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            return (pages * page_size) / (1024**3)
        except (OSError, ValueError):
            pass
    return 8.0


@dataclass(frozen=True)
class SelectedModel:
    spec: ModelSpec
    path: Path
    detected_memory_gb: float


class ModelManager:
    TIER_RANK = {"light": 0, "standard": 1, "full": 2}

    def __init__(self, paths: AppPaths, settings: Settings):
        self.paths = paths
        self.settings = settings
        self.process: subprocess.Popen[bytes] | None = None
        self.selected: SelectedModel | None = None
        self._log_handle: Any | None = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.settings.port}"

    def select_model(self, memory_gb: float | None = None) -> SelectedModel:
        memory_gb = total_memory_gb() if memory_gb is None else memory_gb
        if memory_gb < self.settings.light_below_gb:
            desired = "light"
        elif memory_gb >= self.settings.full_from_gb:
            desired = "full"
        else:
            desired = "standard"

        available = [
            (spec, self.paths.models / spec.filename)
            for spec in self.settings.models
            if (self.paths.models / spec.filename).is_file()
        ]
        if not available:
            raise FileNotFoundError(
                "No hay modelos GGUF instalados. Ejecute scripts/prepare_usb.ps1."
            )

        desired_rank = self.TIER_RANK.get(desired, 1)
        compatible = [
            item for item in available if self.TIER_RANK.get(item[0].tier, 1) <= desired_rank
        ]
        pool = compatible or available
        spec, path = max(pool, key=lambda item: self.TIER_RANK.get(item[0].tier, 1))
        self.selected = SelectedModel(spec=spec, path=path, detected_memory_gb=memory_gb)
        return self.selected

    def find_server(self) -> Path:
        names = ("llama-server.exe", "llama-server")
        candidates = [self.paths.runtime / "llama.cpp" / name for name in names]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(
            "No se encontró runtime/llama.cpp/llama-server.exe. Prepare la memoria antes de usarla."
        )

    def is_healthy(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/health", timeout=1) as response:
                return response.status == 200
        except (urllib.error.URLError, TimeoutError):
            return False

    def start(self, timeout_seconds: int = 60) -> SelectedModel:
        if self.process and self.process.poll() is None and self.is_healthy():
            if self.selected is None:
                return self.select_model()
            return self.selected

        selected = self.select_model()
        server = self.find_server()
        threads = max(1, min(8, (os.cpu_count() or 4) - 1))
        command = [
            str(server),
            "--model",
            str(selected.path),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.settings.port),
            "--ctx-size",
            str(self.settings.context_size),
            "--threads",
            str(threads),
            "--jinja",
            "--no-webui",
        ]
        self.paths.logs.mkdir(parents=True, exist_ok=True)
        self._log_handle = (self.paths.logs / "llama-server.log").open("ab")
        creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self.process = subprocess.Popen(
            command,
            cwd=self.paths.root,
            stdin=subprocess.DEVNULL,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
            creationflags=creation_flags,
        )

        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(
                    "llama-server terminó antes de iniciar. Revise logs/llama-server.log."
                )
            if self.is_healthy():
                return selected
            time.sleep(0.5)
        self.stop()
        raise TimeoutError("El modelo local no respondió dentro del tiempo esperado.")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        self.process = None
        if self._log_handle:
            self._log_handle.close()
            self._log_handle = None


class LlamaClient:
    def __init__(self, base_url: str):
        if not base_url.startswith(("http://127.0.0.1:", "http://localhost:")):
            raise ValueError("El cliente local solo puede conectarse a localhost.")
        self.base_url = base_url.rstrip("/")

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 900,
        timeout: int = 180,
    ) -> str:
        payload = json.dumps(
            {
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"El modelo local devolvió HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError("No fue posible comunicarse con el modelo local.") from exc

        try:
            return str(result["choices"][0]["message"]["content"]).strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(
                "La respuesta del modelo local no tiene el formato esperado."
            ) from exc
