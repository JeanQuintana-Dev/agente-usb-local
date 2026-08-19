from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .database import KnowledgeDatabase
from .mcp_server import run_mcp
from .model import ModelManager, total_memory_gb
from .paths import AppPaths
from .settings import load_settings


def diagnose(paths: AppPaths) -> int:
    paths.ensure()
    settings = load_settings(paths)
    database = KnowledgeDatabase(paths.database)
    database.initialize()
    manager = ModelManager(paths, settings)
    available_models = [
        {
            "id": spec.id,
            "tier": spec.tier,
            "path": str(paths.models / spec.filename),
            "installed": (paths.models / spec.filename).is_file(),
        }
        for spec in settings.models
    ]
    report = {
        "root": str(paths.root),
        "root_writable": paths.root.exists() and paths.root.is_dir(),
        "database": str(paths.database),
        "memory_gb": round(total_memory_gb(), 2),
        "llama_server": str(manager.find_server())
        if any(
            (paths.runtime / "llama.cpp" / name).is_file()
            for name in ("llama-server.exe", "llama-server")
        )
        else None,
        "models": available_models,
        "documents": len(database.list_documents()),
        "conversations": len(database.list_conversations()),
        "offline_only": settings.rules.offline_only,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    executable_name = Path(sys.executable).stem.casefold()
    if "mcp" in executable_name and getattr(sys, "frozen", False):
        run_mcp(AppPaths.discover())
        return 0

    parser = argparse.ArgumentParser(description="Agente USB Local")
    parser.add_argument("--mcp", action="store_true", help="Inicia el servidor MCP STDIO")
    parser.add_argument("--diagnose", action="store_true", help="Muestra el diagnóstico local")
    args = parser.parse_args(argv)

    paths = AppPaths.discover()
    if args.mcp:
        run_mcp(paths)
        return 0
    if args.diagnose:
        return diagnose(paths)

    from .ui import run_ui

    run_ui(paths)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
