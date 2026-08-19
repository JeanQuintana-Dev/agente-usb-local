# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules, copy_metadata

root = Path(SPECPATH).parent
hiddenimports = collect_submodules(
    "mcp",
    filter=lambda module_name: not module_name.startswith("mcp.cli"),
)
datas = [
    (str(root / "config" / "agent_rules.toml"), "config"),
    (str(root / "config" / "models.toml"), "config"),
]
datas += copy_metadata("mcp")

a = Analysis(
    [str(root / "src" / "agent_usb_entry.py")],
    pathex=[str(root / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

ui = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="INICIAR AGENTE",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)

mcp = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AGENTE USB MCP",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)

bundle = COLLECT(
    ui,
    mcp,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="AgenteUSB",
)
