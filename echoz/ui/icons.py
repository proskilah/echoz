"""Iconos vectoriales propios (SVG) y el logo de Echoz dibujado con QPainter.

No dependen de fuentes del sistema ni de archivos externos, así se ven nítidos a
cualquier tamaño y escala de pantalla.
"""

from __future__ import annotations

import functools

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient, QTransform,
)
from PySide6.QtSvg import QSvgRenderer

from echoz.ui import theme

_S = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'

ICONS = {
    "mixer": '<path d="M5 4v6"/><path d="M5 14v6"/><circle cx="5" cy="12" r="2"/><path d="M12 4v2"/><path d="M12 10v10"/><circle cx="12" cy="8" r="2"/><path d="M19 4v10"/><path d="M19 18v2"/><circle cx="19" cy="16" r="2"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M7.5 14h9"/>',
    "ducking": '<path d="M3 12h2"/><path d="M7 8v8"/><path d="M11 5v14"/><path d="M15 9v6"/><path d="M19 11v2"/>',
    "display": '<rect x="3" y="4" width="18" height="12" rx="2.5"/><path d="M8 20h8"/><path d="M12 16v4"/><path d="M7.5 12.5h6" />',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "volume": '<path d="M11 5 6 9H3v6h3l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/>',
    "volume_off": '<path d="M11 5 6 9H3v6h3l5 4V5z"/><path d="m22 9-6 6"/><path d="m16 9 6 6"/>',
    "pin": '<path d="M12 17v5"/><path d="M9 3h6l-1 6 3 3v2H7v-2l3-3-1-6z"/>',
    "pin_off": '<path d="M12 17v5"/><path d="M9 3h6l-1 6 3 3v2H7v-2l3-3-1-6z"/><path d="M3 3l18 18"/>',
    "more": '<circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/>',
    "power": '<path d="M12 3v9"/><path d="M6.4 6.4a8 8 0 1 0 11.2 0"/>',
    "focus": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "check": '<path d="m5 12 5 5L20 7"/>',
    "github": '<path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/>',
    "arrow_down": '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
    "chevron_down": '<path d="m6 9 6 6 6-6"/>',
    "chevron_right": '<path d="m9 6 6 6-6 6"/>',
    "sparkles": '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
    "speaker": '<rect x="5" y="3" width="14" height="18" rx="2.5"/><circle cx="12" cy="14" r="3.5"/><path d="M12 7h.01"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2.5"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/>',
    "play": '<path d="M7 4.5v15l12.5-7.5z" fill="{c}"/>',
    "pause": '<rect x="6" y="4.5" width="4" height="15" rx="1.2" fill="{c}"/><rect x="14" y="4.5" width="4" height="15" rx="1.2" fill="{c}"/>',
    "skip": '<path d="M5 5v14l10-7z" fill="{c}"/><path d="M19 5v14"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
    "trash": '<path d="M4 7h16"/><path d="M10 11v6M14 11v6"/><path d="M6 7l1 13h10l1-13"/><path d="M9 7V4h6v3"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "download": '<path d="M12 4v11"/><path d="m7 10 5 5 5-5"/><path d="M5 20h14"/>',
    "mic_off": '<path d="M9 9v2a3 3 0 0 0 5.1 2.1"/><path d="M15 9.3V6a3 3 0 0 0-5.7-1.3"/><path d="M5 11a7 7 0 0 0 11.9 5"/><path d="M19 11a7 7 0 0 1-.3 2"/><path d="M12 18v3"/><path d="M3 3l18 18"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "upload": '<path d="M12 20V9"/><path d="m7 14 5-5 5 5"/><path d="M5 4h14"/>',
    "bolt": '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>',
    "arrow_up": '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    "reset": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
}


@functools.lru_cache(maxsize=256)
def _render(name: str, color: str, size: int, stroke: float, dpr: float) -> QPixmap:
    svg = _S.format(c=color, w=stroke, body=ICONS[name].replace("{c}", color))
    r = QSvgRenderer(QByteArray(svg.encode()))
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r.render(p)
    p.end()
    px.setDevicePixelRatio(dpr)
    return px


def pixmap(name: str, color: str | None = None, size: int = 18, stroke: float = 1.9, dpr: float = 2.0) -> QPixmap:
    return _render(name, color or theme.current().text, size, stroke, dpr)


def icon(name: str, color: str | None = None, size: int = 18, stroke: float = 1.9) -> QIcon:
    ic = QIcon()
    ic.addPixmap(pixmap(name, color, size, stroke))
    return ic


# ---------------------------------------------------------------------------
# Logo
# ---------------------------------------------------------------------------

def _pill(x: float, y: float, w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), min(w, h) / 2, min(w, h) / 2)
    return path


LOGO_TOP = "#5B21B6"      # índigo
LOGO_MID = "#9333EA"      # violeta
LOGO_END = "#DB2777"      # magenta
LOGO_ACCENT = "#22D3EE"   # cian neón


def paint_logo(p: QPainter, rect: QRectF, *, mono: QColor | None = None, wave_alpha: float = 1.0) -> None:
    """Logo de Echoz: una «E» en cursiva sobre un cuadrado redondeado con degradado.

    Las tres barras de la E son como los niveles de un mezclador; la del medio, más corta
    y en cian, es el «volumen» que controlas. La inclinación le da el aire rápido/gamer.
    mono: color plano (p. ej. gris en la bandeja cuando Echoz está en pausa).
    """
    s = min(rect.width(), rect.height())
    r = QRectF(rect.x() + (rect.width() - s) / 2, rect.y() + (rect.height() - s) / 2, s, s)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    box = QPainterPath()
    box.addRoundedRect(r, s * 0.235, s * 0.235)
    if mono is not None:
        p.fillPath(box, mono)
    else:
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0.0, QColor(LOGO_TOP))
        g.setColorAt(0.5, QColor(LOGO_MID))
        g.setColorAt(1.0, QColor(LOGO_END))
        p.fillPath(box, g)
        if s >= 32:
            shine = QRadialGradient(QPointF(r.x() + s * 0.25, r.y() + s * 0.15), s * 0.8)
            shine.setColorAt(0.0, QColor(255, 255, 255, 50))
            shine.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillPath(box, shine)

    small = s < 28
    th = s * (0.14 if small else 0.105)          # grosor de las barras (más gruesas en tamaños pequeños)
    gap = s * (0.075 if small else 0.095)
    total = 3 * th + 2 * gap
    top = r.y() + (s - total) / 2
    left = r.x() + s * 0.28
    white = _pill(left, top, s * 0.45, th).united(_pill(left, top + 2 * (th + gap), s * 0.41, th))
    white = white.united(_pill(left, top, th, total))
    mid = _pill(left + th * 0.5, top + th + gap, s * 0.34 - th * 0.5, th)
    c = r.center()
    skew = QTransform().translate(c.x(), c.y()).shear(-0.15, 0).translate(-c.x(), -c.y())
    fg = QColor(255, 255, 255)
    fg.setAlphaF(wave_alpha)
    p.fillPath(skew.map(white), fg)
    acc = QColor(fg) if mono is not None else QColor(LOGO_ACCENT)
    acc.setAlphaF(wave_alpha)
    p.fillPath(skew.map(mid), acc)
    p.restore()


def logo_pixmap(size: int, dpr: float = 2.0, **kw) -> QPixmap:
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.fill(Qt.GlobalColor.transparent)
    px.setDevicePixelRatio(dpr)
    p = QPainter(px)
    paint_logo(p, QRectF(0, 0, size, size), **kw)
    p.end()
    return px


def logo_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        ic.addPixmap(logo_pixmap(s, 1.0))
    return ic


def ring_path(rect: QRectF, start_deg: float, span_deg: float) -> QPainterPath:
    path = QPainterPath()
    path.arcMoveTo(rect, start_deg)
    path.arcTo(rect, start_deg, span_deg)
    return path

