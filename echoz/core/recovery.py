"""Recuerda en disco lo que Echoz ha cambiado de forma temporal (ducking y modo focus).

Windows guarda el volumen y el silencio de cada app. Si el PC se apaga (o Echoz o la app
se cierran) mientras la música está bajada por el ducking, la app volvería la próxima vez
con ese volumen bajado, y silenciada si estaba el modo focus. Con este archivo se le
devuelve lo que tenía en cuanto vuelve a aparecer.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)


class RecoveryStore:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else None      # None: solo en memoria

    def load(self) -> tuple[dict[str, tuple[float, float]], set[str]]:
        """({app: (volumen del usuario, factor mínimo del ducking)}, {apps silenciadas})."""
        volumes, muted = {}, set()
        if self.path is None or not self.path.exists():
            return volumes, muted
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for app_id, (base, reduce_to) in data["volumes"].items():
                volumes[str(app_id)] = (min(1.0, max(0.0, float(base))), min(1.0, max(0.0, float(reduce_to))))
            muted = {str(a) for a in data["muted"]}
        except Exception:
            log.warning("recovery.json ilegible; se ignora")
        return volumes, muted

    def save(self, volumes: dict[str, tuple[float, float]], muted: set[str]) -> None:
        if self.path is None:
            return
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"volumes": volumes, "muted": sorted(muted)}), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            log.debug("No se pudo guardar recovery.json", exc_info=True)
