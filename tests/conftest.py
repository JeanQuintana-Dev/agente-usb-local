from __future__ import annotations

from pathlib import Path

import pytest

from agent_usb.paths import AppPaths


@pytest.fixture
def app_paths(tmp_path: Path) -> AppPaths:
    paths = AppPaths(
        root=tmp_path,
        config=tmp_path / "config",
        data=tmp_path / "data",
        documents=tmp_path / "data" / "documents",
        database=tmp_path / "data" / "knowledge.sqlite3",
        models=tmp_path / "models",
        runtime=tmp_path / "runtime",
        logs=tmp_path / "logs",
        backups=tmp_path / "backups",
    )
    paths.ensure()
    return paths
