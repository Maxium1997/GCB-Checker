# -*- mode: python ; coding: utf-8 -*-
# 建置：pyinstaller GCBChecker.spec  →  dist/GCBChecker.exe
from pathlib import Path

root = Path(SPECPATH)

a = Analysis(
    [str(root / "agent" / "run_gcbchecker.py")],
    pathex=[str(root / "agent")],
    datas=[
        (str(root / "agent" / "gcbchecker" / "templates"), "gcbchecker/templates"),
        (str(root / "rules" / "packs"), "rules/packs"),
    ],
    hiddenimports=["gcbchecker.collectors.windows"],
    excludes=["tkinter", "unittest", "pydoc"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="GCBChecker",
    console=True,
    uac_admin=True,
    upx=False,
)
