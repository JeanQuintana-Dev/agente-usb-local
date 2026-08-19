from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    root: Path
    config: Path
    data: Path
    documents: Path
    database: Path
    models: Path
    runtime: Path
    logs: Path
    backups: Path

    @classmethod
    def discover(cls) -> AppPaths:
        override = os.environ.get("AGENT_USB_HOME")
        if override:
            root = Path(override).expanduser().resolve()
        elif getattr(sys, "frozen", False):
            root = Path(sys.executable).resolve().parent
        else:
            root = Path(__file__).resolve().parents[2]

        config = root / "config"
        if getattr(sys, "frozen", False) and not config.exists():
            bundled_config = Path(getattr(sys, "_MEIPASS", root)) / "config"
            if bundled_config.exists():
                config = bundled_config

        return cls(
            root=root,
            config=config,
            data=root / "data",
            documents=root / "data" / "documents",
            database=root / "data" / "knowledge.sqlite3",
            models=root / "models",
            runtime=root / "runtime",
            logs=root / "logs",
            backups=root / "backups",
        )

    def ensure(self) -> None:
        for directory in (
            self.config,
            self.data,
            self.documents,
            self.models,
            self.runtime,
            self.logs,
            self.backups,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def contains(self, candidate: Path) -> bool:
        try:
            candidate.resolve().relative_to(self.root.resolve())
        except ValueError:
            return False
        return True

    def require_internal(self, candidate: Path) -> Path:
        resolved = candidate.resolve()
        if not self.contains(resolved):
            raise ValueError("La ruta solicitada está fuera de la memoria USB.")
        return resolved
