"""Icono de la bandeja del sistema.

En vez de texto diminuto (v7), el icono muestra:
- En pausa: el logo en gris con una insignia de pausa.
- Activo sin app: el logo a color.
- Activo con app: el icono real de la app rodeado por un anillo que indica el
  volumen (rojo si está silenciada). Punto naranja = modo focus.
El detalle ("Spotify 45 %") va en el tooltip.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import provider

SIZES = (16, 20, 24, 32, 40, 48, 64)


def render_tray_pixmap(size: int, *, enabled: bool, app: str | None, name: str = "",
                       volume: float | None = None, muted=False, focus=False, accent="#A78BFA",
                       mic_muted=False) -> QPixmap:
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    full = QRectF(0, 0, size, size)

    if not enabled:
        icons.paint_logo(p, full.adjusted(0.5, 0.5, -0.5, -0.5), mono=QColor("#5B5B6B"), wave_alpha=0.75)
        if size >= 20:
            b = size * 0.46
            badge = QRectF(size - b, size - b, b, b)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#1F1F28"))
            p.drawEllipse(badge)
            p.setBrush(QColor("#E5E7EB"))
            bw, bh = b * 0.14, b * 0.42
            cx, cy = badge.center().x(), badge.center().y()
            p.drawRoundedRect(QRectF(cx - bw * 1.6, cy - bh / 2, bw, bh), bw / 2, bw / 2)
            p.drawRoundedRect(QRectF(cx + bw * 0.6, cy - bh / 2, bw, bh), bw / 2, bw / 2)
    elif not app:
        icons.paint_logo(p, full.adjusted(0.5, 0.5, -0.5, -0.5))
    else:
        ring_w = max(2.0, size * 0.12)
        inner = full.adjusted(ring_w + size * 0.04, ring_w + size * 0.04, -(ring_w + size * 0.04), -(ring_w + size * 0.04))
        # Icono de la app
        app_px = provider().pixmap(app, max(8, int(inner.width())), name, dpr=1.0)
        p.drawPixmap(inner.toRect(), app_px)
        # Anillo de volumen
        rr = full.adjusted(ring_w / 2, ring_w / 2, -ring_w / 2, -ring_w / 2)
        track = QPen(QColor(255, 255, 255, 55), ring_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        p.setPen(track)
        p.drawEllipse(rr)
        if volume is not None:
            col = QColor("#F87171") if muted else QColor(accent)
            pen = QPen(col, ring_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap if size >= 24 else Qt.PenCapStyle.FlatCap)
            p.setPen(pen)
            span = -int(360 * 16 * max(0.0, min(1.0, volume)))
            if muted:
                span = -360 * 16
            p.drawArc(rr, 90 * 16, span)
    if mic_muted and size >= 16:
        # Insignia roja con un micro tachado abajo a la izquierda
        d = size * 0.44
        badge = QRectF(0.5, size - d - 0.5, d, d)
        p.setPen(QPen(QColor("#13131A"), max(1.0, size * 0.05)))
        p.setBrush(QColor("#EF4444"))
        p.drawEllipse(badge)
        if size >= 24:
            g = d * 0.72
            p.drawPixmap(QRectF(badge.center().x() - g / 2, badge.center().y() - g / 2, g, g).toRect(),
                         icons.pixmap("mic_off", "#FFFFFF", max(6, int(g)), 2.4, dpr=1.0))
    if focus and enabled:
        d = size * 0.34
        p.setPen(QPen(QColor("#13131A"), max(1.0, size * 0.06)))
        p.setBrush(QColor("#FBBF24"))
        p.drawEllipse(QPointF(size - d / 2 - 0.5, d / 2 + 0.5), d / 2, d / 2)
    p.end()
    return px


def tray_icon(**kw) -> QIcon:
    ic = QIcon()
    for s in SIZES:
        ic.addPixmap(render_tray_pixmap(s, **kw))
    return ic


class Tray(QSystemTrayIcon):
    def __init__(self, controller, show_window, quit_app, parent=None):
        super().__init__(parent)
        self.c = controller
        self._show_window = show_window
        self._quit = quit_app
        self._last_key = None
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self._build_menu)
        self.setContextMenu(self.menu)
        self.activated.connect(self._activated)
        controller.state_changed.connect(self.refresh)
        controller.apps_changed.connect(self.refresh)
        controller.volume_changed.connect(lambda *_: self.refresh())
        controller.mic_state.connect(lambda *_: self.refresh())
        self.refresh()

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self._show_window()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.c.toggle()               # clic central: activar / pausar sin abrir nada

    def force_refresh(self):
        self._last_key = None
        self.refresh()

    def refresh(self):
        c = self.c
        app = c.selected if c.enabled else None
        a = c.apps.get(app) if app else None
        vol = a.volume if a else None
        muted = a.muted if a else False
        mic = bool(c.mic_muted)
        key = (c.enabled, app, None if vol is None else round(vol, 2), muted, c.focus, theme.current().accent, mic)
        if key != self._last_key:
            self._last_key = key
            self.setIcon(tray_icon(enabled=c.enabled, app=app, name=c.app_name(app), volume=vol, muted=muted,
                                   focus=c.focus, accent=theme.current().accent, mic_muted=mic))
        if not c.enabled:
            tip = tr("tray.tip.off")
        elif app and vol is not None:
            tip = tr("tray.tip.app", app=c.app_name(app), vol=round(vol * 100))
            if muted:
                tip += f" · {tr('osd.muted')}"
        elif app:
            tip = f"{tr('tray.tip.on')} · {c.app_name(app)}"
        else:
            tip = tr("tray.tip.on")
        if c.focus:
            tip += f" · {tr('state.focus')}"
        if mic:
            tip += f" · {tr('state.mic_muted')}"
        self.setToolTip(tip)

    def _build_menu(self):
        c = self.c
        m = self.menu
        m.clear()
        act = QAction(tr("tray.disable") if c.enabled else tr("tray.enable"), m)
        act.triggered.connect(c.toggle)
        m.addAction(act)

        sub = m.addMenu(tr("tray.apps"))
        lst = c.cycle_list()
        if not lst:
            empty = sub.addAction(tr("mixer.empty"))
            empty.setEnabled(False)
        for app_id in lst:
            a = sub.addAction(QIcon(provider().pixmap(app_id, 16, c.app_name(app_id))), c.app_name(app_id))
            a.setCheckable(True)
            a.setChecked(app_id == c.selected)
            a.triggered.connect(lambda _=False, x=app_id: c.select_app(x))

        f = QAction(tr("tray.focus"), m)
        f.setCheckable(True)
        f.setChecked(c.focus)
        f.setEnabled(c.enabled and bool(c.selected))
        f.triggered.connect(lambda on: c.set_focus(on))
        m.addAction(f)

        scenes = m.addMenu(icons.icon("layers", size=16), tr("tray.scenes"))
        if not c.settings["scenes"]:
            scenes.addAction(tr("tray.scenes.none")).setEnabled(False)
        for sc in c.settings["scenes"]:
            a = scenes.addAction(sc["name"])
            a.setCheckable(True)
            a.setChecked(sc["id"] == c.active_scene)
            a.triggered.connect(lambda _=False, x=sc["id"]: c.apply_scene(x))

        mic = QAction(tr("tray.mic"), m)
        mic.setCheckable(True)
        mic.setChecked(bool(c.mic_muted))
        mic.setEnabled(c.mic_muted is not None)
        mic.triggered.connect(lambda on: c.set_mic(on, "ui"))
        m.addAction(mic)
        m.addSeparator()
        o = QAction(tr("tray.open"), m)
        o.triggered.connect(self._show_window)
        m.addAction(o)
        q = QAction(tr("tray.quit"), m)
        q.triggered.connect(self._quit)
        m.addAction(q)
