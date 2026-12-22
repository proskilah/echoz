"""Actualizaciones desde GitHub Releases: buscar, descargar e instalar.

Instalación (solo en el Echoz.exe compilado):
  1. Se descarga el Echoz.exe nuevo junto al actual como "Echoz.update.exe".
  2. Se comprueba que el tamaño coincide y que es un ejecutable de Windows.
  3. Se lanza un pequeño script que espera a que Echoz se cierre, reemplaza el
     .exe y lo vuelve a abrir.
La configuración vive en %USERPROFILE%\\.echoz, así que no se toca.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from echoz import __version__

log = logging.getLogger(__name__)

API_URL = "https://api.github.com/repos/proskilah/echoz/releases/latest"
RELEASES_URL = "https://github.com/proskilah/echoz/releases"
ASSET_NAME = "echoz.exe"


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:3]) if nums else (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


def can_self_update() -> bool:
    """Solo el .exe compilado en Windows puede reemplazarse a sí mismo."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def current_exe() -> Path:
    return Path(sys.executable).resolve()


def clean_env(env: dict | None = None, meipass: str | None = None) -> dict:
    """Entorno para lanzar el Echoz.exe nuevo como un programa independiente.

    El .exe de PyInstaller (onefile) deja variables como _PYI_APPLICATION_HOME_DIR o
    _MEIPASS2 que apuntan a SU carpeta temporal (_MEIxxxx). Si el .exe nuevo las hereda,
    cree ser un proceso hijo e intenta cargar python312.dll de esa carpeta, que ya se ha
    borrado al cerrar la versión vieja: "Failed to load Python DLL". Se quitan esas
    variables y cualquier ruta que apunte a la carpeta temporal.
    """
    env = dict(os.environ if env is None else env)
    meipass = meipass if meipass is not None else getattr(sys, "_MEIPASS", None)
    out = {}
    for k, v in env.items():
        if k.upper().startswith(("_PYI", "_MEI")):
            continue
        if meipass and meipass.lower() in str(v).lower():
            if k.upper() == "PATH":
                sep = ";" if ";" in v else os.pathsep
                v = sep.join(p for p in v.split(sep) if p and meipass.lower() not in p.lower())
            else:
                continue
        out[k] = v
    out["PYINSTALLER_RESET_ENVIRONMENT"] = "1"   # PyInstaller >= 6.9: arrancar como proceso nuevo
    return out


def build_swap_script(pid: int, new_exe: Path, exe: Path, args: str = "") -> str:
    """Script .cmd que espera al cierre de Echoz, reemplaza el .exe y lo reinicia."""
    return f"""@echo off
setlocal
set TRIES=0
:wait
tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul
if not errorlevel 1 (
  ping -n 2 127.0.0.1 >nul
  goto wait
)
:swap
move /Y "{new_exe}" "{exe}" >nul 2>&1
if errorlevel 1 (
  set /a TRIES+=1
  if %TRIES% GEQ 20 goto launch
  ping -n 2 127.0.0.1 >nul
  goto swap
)
:launch
start "" "{exe}" {args}
del "%~f0"
"""


class Updater(QObject):
    """Busca e instala versiones nuevas. Señales para la interfaz."""

    available = Signal(str, str)         # versión, notas
    up_to_date = Signal()
    progress = Signal(int)               # 0..100
    ready = Signal(str)                  # versión descargada y lista para instalar
    failed = Signal(str)                 # mensaje
    checking = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._net = QNetworkAccessManager(self)
        self.latest: dict | None = None      # {"version", "url", "asset_url", "size", "notes"}
        self.downloaded: Path | None = None
        self._busy = False

    # -- buscar ---------------------------------------------------------------
    def check(self):
        self.checking.emit()
        req = QNetworkRequest(QUrl(API_URL))
        req.setRawHeader(b"Accept", b"application/vnd.github+json")
        req.setRawHeader(b"User-Agent", f"Echoz/{__version__}".encode())
        req.setTransferTimeout(10000)
        reply = self._net.get(req)
        reply.finished.connect(lambda: self._checked(reply))

    def _checked(self, reply):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                self.failed.emit(reply.errorString())
                return
            data = json.loads(bytes(reply.readAll()).decode("utf-8", "replace"))
            info = self.parse_release(data)
            if info is None:
                self.up_to_date.emit()
                return
            self.latest = info
            self.available.emit(info["version"], info["notes"])
        except Exception as e:
            log.debug("Comprobación de actualizaciones fallida", exc_info=True)
            self.failed.emit(str(e))
        finally:
            reply.deleteLater()

    @staticmethod
    def parse_release(data: dict) -> dict | None:
        tag = data.get("tag_name") or ""
        if data.get("draft") or data.get("prerelease") or not is_newer(tag):
            return None
        asset = next((a for a in data.get("assets") or [] if (a.get("name") or "").lower() == ASSET_NAME), None)
        return {
            "version": tag.lstrip("vV"),
            "url": data.get("html_url") or RELEASES_URL,
            "asset_url": asset.get("browser_download_url") if asset else None,
            "size": int(asset.get("size") or 0) if asset else 0,
            "notes": (data.get("body") or "").strip(),
        }

    # -- descargar ---------------------------------------------------------------
    def download(self):
        if self._busy or not self.latest:
            return
        if not can_self_update() or not self.latest.get("asset_url"):
            self.failed.emit("manual")
            return
        self._busy = True
        target = current_exe().with_name("Echoz.update.exe")
        req = QNetworkRequest(QUrl(self.latest["asset_url"]))
        req.setRawHeader(b"User-Agent", f"Echoz/{__version__}".encode())
        req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        req.setTransferTimeout(120000)
        reply = self._net.get(req)
        reply.downloadProgress.connect(
            lambda got, total: self.progress.emit(int(got * 100 / total) if total > 0 else 0))
        reply.finished.connect(lambda: self._downloaded(reply, target))

    def _downloaded(self, reply, target: Path):
        self._busy = False
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                self.failed.emit(reply.errorString())
                return
            data = bytes(reply.readAll())
            expected = self.latest.get("size") or 0
            if not data.startswith(b"MZ") or (expected and len(data) != expected):
                self.failed.emit("El archivo descargado no es válido")
                return
            target.write_bytes(data)
            self.downloaded = target
            self.progress.emit(100)
            self.ready.emit(self.latest["version"])
        except Exception as e:
            log.exception("No se pudo guardar la actualización")
            self.failed.emit(str(e))
        finally:
            reply.deleteLater()

    # -- instalar ------------------------------------------------------------------
    def install_and_restart(self, quit_app, minimized: bool = False) -> bool:
        """Lanza el script de reemplazo y cierra Echoz. Devuelve False si no se pudo."""
        if not self.downloaded or not self.downloaded.exists():
            return False
        try:
            script = Path(tempfile.gettempdir()) / f"echoz-update-{os.getpid()}.cmd"
            args = "--updated" + (" --minimized" if minimized else "")
            enc = "mbcs" if sys.platform == "win32" else "utf-8"   # cmd.exe lee la página de códigos ANSI
            script.write_text(build_swap_script(os.getpid(), self.downloaded, current_exe(), args), encoding=enc)
            flags = 0x08000000 | 0x00000200   # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
            subprocess.Popen(["cmd.exe", "/c", str(script)], creationflags=flags, close_fds=True, env=clean_env())
            log.info("Actualizando a %s", self.latest.get("version") if self.latest else "?")
            quit_app()
            return True
        except Exception:
            log.exception("No se pudo iniciar la actualización")
            return False
