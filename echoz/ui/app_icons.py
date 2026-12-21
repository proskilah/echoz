"""Iconos de las aplicaciones.

Orden: icono personalizado del usuario → icono real del .exe (nítido, sin
descargar nada de internet) → icono descargado por v7 → avatar con la inicial.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from PySide6.QtCore import QFileInfo, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QFileIconProvider

from echoz import paths
from echoz.core.audio import SYSTEM_ID
from echoz.ui import icons, theme

log = logging.getLogger(__name__)

AVATAR_COLORS = ["#8B5CF6", "#EC4899", "#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#06B6D4", "#6366F1"]


class AppIconProvider:
    def __init__(self):
        self._exe_icons: dict[str, QPixmap | None] = {}
        self._cache: dict[tuple, QPixmap] = {}
        self._exes: dict[str, str] = {}
        self._fip = None

    def remember_exe(self, app_id: str, exe: str | None):
        if exe and self._exes.get(app_id) != exe:
            self._exes[app_id] = exe
            self._invalidate(app_id)

    def _invalidate(self, app_id: str):
        for k in [k for k in self._cache if k[0] == app_id]:
            self._cache.pop(k, None)
        self._exe_icons.pop(app_id, None)

    def custom_path(self, app_id: str) -> Path:
        return paths.custom_icons_dir() / f"{app_id}.png"

    def set_custom(self, app_id: str, source: str) -> bool:
        img = QImage(source)
        if img.isNull():
            return False
        img = img.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        ok = img.save(str(self.custom_path(app_id)), "PNG")
        self._invalidate(app_id)
        return ok

    def reset_custom(self, app_id: str):
        try:
            self.custom_path(app_id).unlink(missing_ok=True)
        except OSError:
            pass
        self._invalidate(app_id)

    def _exe_pixmap(self, app_id: str) -> QPixmap | None:
        if app_id in self._exe_icons:
            return self._exe_icons[app_id]
        px = None
        exe = self._exes.get(app_id)
        if exe:
            try:
                if self._fip is None:
                    self._fip = QFileIconProvider()
                ic = self._fip.icon(QFileInfo(exe))
                sizes = ic.availableSizes()
                best = max(sizes, key=lambda s: s.width()) if sizes else QSize(48, 48)
                cand = ic.pixmap(best)
                if not cand.isNull():
                    px = cand
            except Exception:
                log.debug("Sin icono para %s", exe, exc_info=True)
        self._exe_icons[app_id] = px
        return px

    def _file_pixmap(self, path: Path) -> QPixmap | None:
        if path.exists():
            px = QPixmap(str(path))
            if not px.isNull():
                return px
        return None

    def pixmap(self, app_id: str, size: int, name: str = "", dpr: float = 2.0) -> QPixmap:
        key = (app_id, size, dpr)
        if key in self._cache:
            return self._cache[key]
        src = (self._file_pixmap(self.custom_path(app_id))
               or (None if app_id == SYSTEM_ID else self._exe_pixmap(app_id))
               or self._file_pixmap(paths.legacy_icons_dir() / f"{app_id}.png"))
        if src is not None:
            out = src.scaled(int(size * dpr), int(size * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
            out.setDevicePixelRatio(dpr)
        else:
            out = self.avatar(app_id, size, name, dpr)
        self._cache[key] = out
        return out

    def has_real_icon(self, app_id: str) -> bool:
        return (self.custom_path(app_id).exists() or self._exe_pixmap(app_id) is not None
                or (paths.legacy_icons_dir() / f"{app_id}.png").exists())

    @staticmethod
    def avatar(app_id: str, size: int, name: str = "", dpr: float = 2.0) -> QPixmap:
        px = QPixmap(int(size * dpr), int(size * dpr))
        px.fill(Qt.GlobalColor.transparent)
        px.setDevicePixelRatio(dpr)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if app_id == SYSTEM_ID:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.current().surface3))
            p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
            ic = icons.pixmap("speaker", theme.current().text2, int(size * 0.62), 1.8)
            off = size * 0.19
            p.drawPixmap(QRectF(off, off, size * 0.62, size * 0.62).toRect(), ic)
        else:
            h = int(hashlib.md5(app_id.encode()).hexdigest()[:6], 16)
            col = QColor(AVATAR_COLORS[h % len(AVATAR_COLORS)])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
            letter = (name or app_id or "?").strip()[:1].upper()
            f = theme.ui_font(max(6.0, size * 0.33), QFont.Weight.Bold)
            p.setFont(f)
            p.setPen(QColor("white"))
            p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, letter)
        p.end()
        return px


_provider: AppIconProvider | None = None


def provider() -> AppIconProvider:
    global _provider
    if _provider is None:
        _provider = AppIconProvider()
    return _provider

