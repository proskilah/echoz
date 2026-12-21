# -*- mode: python ; coding: utf-8 -*-
# Genera dist/Echoz.exe:  pyinstaller echoz.spec
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules("winrt") + collect_submodules("comtypes") + ["pycaw.pycaw", "pycaw.constants"]

a = Analysis(
    ["run_echoz.py"],
    pathex=["."],
    datas=[("assets/echoz.ico", "assets")],
    hiddenimports=hidden,
    excludes=["tkinter", "ttkbootstrap", "keyboard", "pystray", "requests", "PySide6.QtWebEngineCore",
              "PySide6.QtQml", "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtMultimedia"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="Echoz",
    icon="assets/echoz.ico",
    console=False,
    upx=False,
    version="tools/version_info.txt",
)
