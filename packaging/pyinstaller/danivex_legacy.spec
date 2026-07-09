# -*- mode: python ; coding: utf-8 -*-

import os

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

datas = [
    (os.path.join(ROOT, "assets"), "assets"),
    (os.path.join(ROOT, "data"), "data"),
    (os.path.join(ROOT, "resources", "legacy", "scrcpy"), os.path.join("resources", "scrcpy")),
    (os.path.join(ROOT, "resources", "legacy", "platform-tools"), os.path.join("resources", "platform-tools")),
    (os.path.join(ROOT, "resources", "legacy", "tools"), os.path.join("resources", "tools")),
]

a = Analysis(
    [os.path.join(ROOT, "launcher", "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=["pypresence"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[os.path.join(ROOT, "packaging", "pyinstaller", "hooks", "runtime_legacy_theme.py")],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DANIVEX Mobilador Legacy",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "assets", "icono.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DANIVEX Mobilador Legacy",
)
