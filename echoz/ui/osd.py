"""OSD: la barra flotante que aparece sobre el juego.

No roba el foco ni recibe clics (el juego sigue teniendo el teclado y el ratón).
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from echoz.core import win32
from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import provider

BASE_W, BASE_H = 320, 68          # medidas a escala 1
SCALES = {"small": 0.6, "normal": 0.75, "large": 1.0}
MIN_SCALE = 0.55                  # más pequeña ya no se lee
REF_WIDTH = 1920                  # ancho de pantalla para el que están pensadas las escalas


def osd_scale(size: str, screen_w: int = REF_WIDTH, screen_h: int = 1080) -> float:
    """Escala de la barra. En pantallas (o resoluciones de juego) pequeñas se reduce, para
    que ocupe siempre una parte parecida del ancho; en las grandes no crece."""
    base = SCALES.get(size, SCALES["normal"])
    width = min(screen_w, screen_h * 16 / 9)      # en ultrapanorámicas cuenta la altura
    return max(MIN_SCALE, min(base, base * width / REF_WIDTH))


def _cover_image(data: dict) -> QImage | None:
    """Convierte (una sola vez) los bytes de la portada en QImage."""
    if "cover_img" in data:
        return data["cover_img"]
    img = None
    raw = data.get("cover")
    if raw:
        cand = QImage()
        if cand.loadFromData(raw):
            img = cand
    data["cover_img"] = img
    return img


def paint_osd(p: QPainter, rect: QRectF, data: dict, scale: float = 1.0) -> None:
    """Dibuja el contenido del OSD (lo usan la ventana flotante y la vista previa)."""
    pal = theme.current()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    s = scale
    radius = 18 * s

    # Panel
    bg = QColor(pal.surface)
    bg.setAlphaF(0.97)
    p.setPen(QPen(QColor(pal.border), 1))
    p.setBrush(bg)
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

    kind = data.get("kind", "message")
    pad = 14 * s
    icon_sz = 38 * s
    ix, iy = rect.x() + pad, rect.y() + (rect.height() - icon_sz) / 2
    icon_rect = QRectF(ix, iy, icon_sz, icon_sz)

    app = data.get("app")
    cover = _cover_image(data)
    if kind in ("mic", "scene"):
        muted = kind == "mic" and data.get("muted")
        circle = QColor(pal.danger if muted else pal.accent)
        circle.setAlphaF(0.20)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(circle)
        p.drawEllipse(icon_rect)
        glyph = "layers" if kind == "scene" else ("mic_off" if muted else "mic")
        g = icon_sz * 0.56
        p.drawPixmap(QRectF(icon_rect.center().x() - g / 2, icon_rect.center().y() - g / 2, g, g).toRect(),
                     icons.pixmap(glyph, pal.danger if muted else pal.accent, int(g), 2.0))
    elif cover is not None:
        # Portada del álbum con esquinas redondeadas + icono pequeño de la app
        clip = QPainterPath()
        clip.addRoundedRect(icon_rect, 8 * s, 8 * s)
        p.save()
        p.setClipPath(clip)
        p.drawImage(icon_rect, cover)
        p.restore()
        if app:
            b = 18 * s
            badge = QRectF(icon_rect.right() - b + 4 * s, icon_rect.bottom() - b + 4 * s, b, b)
            p.drawPixmap(badge.toRect(), provider().pixmap(app, int(round(b)), data.get("name", "")))
    elif app:
        px = provider().pixmap(app, int(round(icon_sz)), data.get("name", ""))
        p.drawPixmap(icon_rect.toRect(), px)
    else:
        mono = None
        if kind == "state" and not data.get("on"):
            mono = QColor(pal.surface3)
        icons.paint_logo(p, icon_rect, mono=mono)

    tx = icon_rect.right() + 12 * s
    right_w = 56 * s
    text_w = rect.right() - pad - tx - (right_w if kind in ("volume", "state", "playback", "mic") else 0)
    fs = s ** 0.6 if s < 1 else s          # la letra encoge menos que la barra, para que se lea
    title_f = theme.ui_font(10.5 * fs, QFont.Weight.DemiBold)
    small_f = theme.ui_font(8.8 * fs)
    big_f = theme.ui_font(17 * s, QFont.Weight.Bold)
    cy = rect.center().y()

    def draw_text(text, font, color, y, h):
        p.setFont(font)
        p.setPen(QColor(color))
        el = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(text_w))
        p.drawText(QRectF(tx, y, text_w, h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                   | Qt.TextFlag.TextDontClip, el)

    if kind == "volume":
        vol = data.get("volume")
        muted = data.get("muted")
        draw_text(data.get("name", ""), title_f, pal.text, cy - 21 * s, 20 * s)
        right = QRectF(rect.right() - pad - right_w, rect.y(), right_w, rect.height())
        if vol is None:
            draw_text(data.get("detail") or tr("osd.missing"), small_f, pal.text2, cy + 1 * s, 18 * s)
        else:
            bar = QRectF(tx, cy + 6 * s, text_w, 6 * s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal.surface3))
            p.drawRoundedRect(bar, bar.height() / 2, bar.height() / 2)
            fill = QRectF(bar.x(), bar.y(), max(bar.height(), bar.width() * vol), bar.height())
            if vol > 0:
                p.setBrush(QColor(pal.text3 if muted else pal.accent))
                p.drawRoundedRect(fill, bar.height() / 2, bar.height() / 2)
            if muted:
                ic = icons.pixmap("volume_off", pal.danger, int(26 * s), 2.0)
                p.drawPixmap(QRectF(right.center().x() - 13 * s, cy - 13 * s, 26 * s, 26 * s).toRect(), ic)
            else:
                p.setFont(big_f)
                p.setPen(QColor(pal.text))
                p.drawText(right, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{round(vol * 100)}")
    elif kind == "state":
        detail = data.get("detail") or ""
        if detail:
            draw_text(data.get("text", ""), title_f, pal.text, cy - 21 * s, 20 * s)
            draw_text(detail, small_f, pal.text2, cy + 1 * s, 18 * s)
        else:
            draw_text(data.get("text", ""), title_f, pal.text, rect.y(), rect.height())
        on = bool(data.get("on"))
        col = QColor(pal.warning if data.get("focus") and on else (pal.success if on else pal.text3))
        pill = QRectF(rect.right() - pad - 46 * s, cy - 11 * s, 46 * s, 22 * s)
        bgc = QColor(col)
        bgc.setAlphaF(0.18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bgc)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        p.setFont(theme.ui_font(8.5 * fs, QFont.Weight.Bold))
        p.setPen(col)
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, "ON" if on else "OFF")
    elif kind == "mic":
        muted = bool(data.get("muted"))
        draw_text(data.get("text", ""), title_f, pal.text, rect.y(), rect.height())
        col = QColor(pal.danger if muted else pal.success)
        pill = QRectF(rect.right() - pad - 46 * s, cy - 11 * s, 46 * s, 22 * s)
        bgc = QColor(col)
        bgc.setAlphaF(0.18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bgc)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        p.setFont(theme.ui_font(8.5 * fs, QFont.Weight.Bold))
        p.setPen(col)
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, "OFF" if muted else "ON")
    elif kind == "scene":
        draw_text(data.get("text", ""), title_f, pal.text, cy - 21 * s, 20 * s)
        draw_text(data.get("detail", ""), small_f, pal.text2, cy + 1 * s, 18 * s)
    elif kind == "track":
        draw_text(data.get("title", ""), title_f, pal.text, cy - 21 * s, 20 * s)
        draw_text(data.get("artist", "") or data.get("name", ""), small_f, pal.text2, cy + 1 * s, 18 * s)
    elif kind == "playback":
        playing = bool(data.get("playing"))
        head = tr("osd.playing") if playing else tr("osd.paused")
        title = data.get("title") or data.get("name", "")
        draw_text(title or head, title_f, pal.text, cy - 21 * s, 20 * s)
        sub = head if title else ""
        if data.get("artist"):
            sub = f"{head} · {data['artist']}"
        draw_text(sub, small_f, pal.text2, cy + 1 * s, 18 * s)
        d = 34 * s
        circ = QRectF(rect.right() - pad - d, cy - d / 2, d, d)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal.accent if playing else pal.surface3))
        p.drawEllipse(circ)
        glyph = icons.pixmap("play" if playing else "pause", pal.accent_text if playing else pal.text, int(16 * s), 1.5)
        g = 16 * s
        p.drawPixmap(QRectF(circ.center().x() - g / 2 + (1.5 * s if playing else 0), circ.center().y() - g / 2, g, g).toRect(), glyph)
    else:
        draw_text(data.get("text", ""), title_f, pal.text, rect.y(), rect.height())


class OsdView(QWidget):
    """Vista estática del OSD para la página de ajustes."""

    def __init__(self, data: dict, scale=1.0, parent=None):
        super().__init__(parent)
        self.data = data
        self.scale = scale
        self.setFixedSize(round(BASE_W * scale), round(BASE_H * scale))

    def set_scale(self, scale):
        self.scale = scale
        self.setFixedSize(round(BASE_W * scale), round(BASE_H * scale))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        paint_osd(p, QRectF(0, 0, self.width(), self.height()), self.data, self.scale)


class OsdWindow(QWidget):
    def __init__(self, settings):
        super().__init__(None)
        self.settings = settings
        self.data: dict = {}
        self.setWindowFlags(
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)
        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._anim_done)
        self._fading_out = False
        self._scale = SCALES["normal"]

    def _place(self):
        screen = QGuiApplication.primaryScreen()
        if self.settings["osd"].get("screen", "active") == "active":
            name = win32.foreground_monitor_name()
            if name:
                screen = next((sc for sc in QGuiApplication.screens() if sc.name() == name), screen)
        geo = screen.availableGeometry() if screen else None
        if geo is None:
            return
        full = screen.geometry()
        s = self._scale = osd_scale(self.settings["osd"]["size"], full.width(), full.height())
        w, h = round(BASE_W * s), round(BASE_H * s)
        self.resize(w, h)
        pos = self.settings["osd"]["position"]
        x = geo.x() + (geo.width() - w) // 2
        if pos == "top":
            y = geo.y() + 48
        elif pos == "center":
            y = geo.y() + (geo.height() - h) // 2
        else:
            y = geo.y() + geo.height() - h - 72
        self.move(x, y)

    def show_data(self, data: dict, force=False):
        osd = self.settings["osd"]
        if not osd["enabled"] and not force:
            return
        self.data = data
        self._place()
        target = float(osd["opacity"])
        self._fading_out = False
        self._anim.stop()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
            self._anim.setDuration(120)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.setWindowOpacity(target)
        self.raise_()
        self.update()
        self._hide_timer.start(int(float(osd["duration"]) * 1000))

    def hide_volume(self):
        """Quita la barra de volumen si está visible (los demás avisos se quedan)."""
        if self.isVisible() and self.data.get("kind") == "volume" and not self._fading_out:
            self._hide_timer.stop()
            self._fade_out()

    def _fade_out(self):
        self._fading_out = True
        self._anim.stop()
        self._anim.setDuration(220)
        self._anim.setStartValue(self.windowOpacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _anim_done(self):
        if self._fading_out:
            self.hide()
            self._fading_out = False

    def paintEvent(self, _):
        if not self.data:
            return
        p = QPainter(self)
        paint_osd(p, QRectF(0, 0, self.width(), self.height()), self.data, self._scale)
