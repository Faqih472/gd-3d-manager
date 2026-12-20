# -*- mode: python ; coding: utf-8 -*-
# Build:  python -m PyInstaller --noconfirm mahakarya3d.spec
from PyInstaller.utils.hooks import collect_all

datas = [("scripts", "scripts"), ("assets", "assets")]
binaries = []
hiddenimports = ["moderngl", "glcontext"]
for pkg in ("googleapiclient", "trimesh"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["main.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Mahakarya3D", console=False,
          icon="assets/icon.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="Mahakarya3D")
