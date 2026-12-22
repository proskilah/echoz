"""Historial de apps detectadas.

Cada app que alguna vez reproduce audio se guarda (nombre, ruta del .exe y última vez
vista) en ~/.echoz/apps.json. Así puedes fijarla, darle una tecla o elegir su icono
sin tenerla abierta (p. ej. configurar CS2 antes de lanzar el juego).
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from pathlib import Path

from echoz import paths

log = logging.getLogger(__name__)

IGNORED = {"system", "echoz", "python", "pythonw", "audiodg", "svchost", "explorer",
           # Componentes de Windows que a veces abren una sesión de audio sin ser "apps"
           "textinputhost", "shellexperiencehost", "startmenuexperiencehost", "searchhost",
           "searchapp", "lockapp", "systemsettings", "applicationframehost", "runtimebroker"}
LAST_SEEN_RESOLUTION = 3600   # no reescribir el archivo más de una vez por hora por app


class AppHistory:
    def __init__(self, path: Path | None = None):
        self.path = path or (paths.data_dir() / "apps.json")
        self.apps: dict[str, dict] = {}

    def load(self) -> "AppHistory":
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.apps = {k: v for k, v in data.items() if isinstance(v, dict) and self.trackable(k)}
        except Exception:
            log.exception("apps.json dañado; se empieza de cero")
            self.apps = {}
        return self

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".apps-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.apps, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
        except Exception:
            log.exception("No se pudo guardar apps.json")

    @staticmethod
    def trackable(app_id: str) -> bool:
        return bool(app_id) and app_id not in IGNORED and not app_id.startswith("pid")

    def observe(self, apps, now: float | None = None) -> list[str]:
        """Registra las apps que están sonando. Devuelve los ids nuevos."""
        now = now if now is not None else time.time()
        new, dirty = [], False
        for a in apps:
            if not self.trackable(a.id):
                continue
            entry = self.apps.get(a.id)
            if entry is None:
                self.apps[a.id] = {"name": a.name, "exe": a.exe, "first_seen": now, "last_seen": now}
                new.append(a.id)
                dirty = True
                continue
            if a.exe and entry.get("exe") != a.exe:
                entry["exe"] = a.exe
                dirty = True
            if a.name and entry.get("name") != a.name and not entry.get("renamed"):
                entry["name"] = a.name
                dirty = True
            if now - float(entry.get("last_seen", 0)) > LAST_SEEN_RESOLUTION:
                entry["last_seen"] = now
                dirty = True
        if dirty:
            self.save()
        return new

    def name(self, app_id: str) -> str | None:
        e = self.apps.get(app_id)
        return e.get("name") if e else None

    def exe(self, app_id: str) -> str | None:
        e = self.apps.get(app_id)
        return e.get("exe") if e else None

    def forget(self, app_id: str) -> None:
        if self.apps.pop(app_id, None) is not None:
            self.save()

    def ids_by_recency(self) -> list[str]:
        return sorted(self.apps, key=lambda k: -float(self.apps[k].get("last_seen", 0)))
