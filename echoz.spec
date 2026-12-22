# -*- mode: python ; coding: utf-8 -*-
# Genera dist/Echoz.exe:  pyinstaller echoz.spec
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

# Versión del .exe (Propiedades → Detalles) sacada de echoz/__init__.py
_ver = re.search(r'__version__ = "([^"]+)"', Path("echoz/__init__.py").read_text(encoding="utf-8")).group(1)
_nums = tuple(int(x) for x in _ver.split(".")[:3]) + (0,)
_vi = Path("tools/version_info.txt").read_text(encoding="utf-8")
_vi = re.sub(r"filevers=\([^)]*\)", f"filevers={_nums}", _vi)
_vi = re.sub(r"prodvers=\([^)]*\)", f"prodvers={_nums}", _vi)
_vi = re.sub(r"(StringStruct\('(?:FileVersion|ProductVersion)', ')[^']*'", lambda m: m.group(1) + _ver + "'", _vi)
Path("build").mkdir(exist_ok=True)
Path("build/version_info.txt").write_text(_vi, encoding="utf-8")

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
    version="build/version_info.txt",
)
