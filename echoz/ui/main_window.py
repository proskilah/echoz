"""Ventana principal: barra lateral + barra de estado + páginas."""

from __future__ import annotations

import ctypes

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)

from echoz import __version__
from echoz.core import win32
from echoz.i18n import set_language, tr
from echoz.ui import icons, theme
from echoz.ui.common import CaptureManager, StatusHero
from echoz.ui.pages.display import DisplayPage
from echoz.ui.pages.ducking import DuckingPage
from echoz.ui.pages.hotkeys import HotkeysPage
from echoz.ui.pages.mixer import MixerPage
from echoz.ui.pages.scenes import ScenesPage
from echoz.ui.pages.settings import SettingsPage
from echoz.ui.widgets import label

PAGES = [("mixer", "mixer"), ("scenes", "layers"), ("hotkeys", "keyboard"), ("ducking", "ducking"), ("osd", "display"), ("settings", "settings")]
METER_PAGES = {"mixer", "ducking"}


def apply_theme(app: QApplication, settings) -> None:
    accent = settings["accent"]
    if settings["sync_accent"]:
        accent = win32.windows_accent_color() or accent
    pal = theme.make_palette(settings["theme"], accent)
    theme.set_current(pal)
    app.setStyleSheet(theme.stylesheet(pal))
    app.setFont(theme.ui_font(10))


def dark_title_bar(widget: QWidget, dark: bool) -> None:
    if not win32.IS_WINDOWS:
        return
    try:
        hwnd = int(widget.winId())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10 antiguos)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("pillAccent")
        self.setStyleSheet("padding: 9px 16px; border-radius: 12px; font-size: 9.5pt;")
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_text(self, text, ms=3500):
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        self.move((p.width() - self.width()) // 2, p.height() - self.height() - 24)
        self.raise_()
        self.show()
        self._timer.start(ms)


class MainWindow(QMainWindow):
    def __init__(self, controller, osd_window, quit_app, updates=None):
        super().__init__()
        self.c = controller
        self.osd_window = osd_window
        self._quit_app = quit_app
        self._page = "mixer"
        self._told_tray = False
        self.setWindowTitle("Echoz")
        self.setWindowIcon(icons.logo_icon())
        self.setMinimumSize(QSize(980, 640))
        self.resize(1180, 780)
        self.capture = CaptureManager(controller, self)
        # El actualizador tiene que existir ANTES de construir las páginas: si no, la tarjeta
        # de Ajustes se creaba sin él y el botón "Buscar ahora" quedaba desactivado (8.1–8.3.0).
        self.updates = updates
        self.build()
        controller.settings_changed.connect(self._settings_changed)

    # -- construcción ------------------------------------------------------------
    def build(self):
        old = self.centralWidget()
        root = QWidget()
        root.setObjectName("root")
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._sidebar())

        content = QWidget()
        content.setObjectName("content")
        v = QVBoxLayout(content)
        v.setContentsMargins(28, 22, 28, 0)
        v.setSpacing(16)
        self.hero = StatusHero(self.c)
        v.addWidget(self.hero)

        self.stack = QStackedWidget()
        self.pages = {
            "mixer": MixerPage(self.c, self.capture),
            "scenes": ScenesPage(self.c, self.capture),
            "hotkeys": HotkeysPage(self.c, self.capture),
            "ducking": DuckingPage(self.c),
            "osd": DisplayPage(self.c, self.osd_window),
            "settings": SettingsPage(self.c, self),
        }
        for key, _ in PAGES:
            sc = QScrollArea()
            sc.setWidgetResizable(True)
            sc.setFrameShape(QFrame.Shape.NoFrame)
            holder = QWidget()
            hl = QVBoxLayout(holder)
            hl.setContentsMargins(0, 0, 8, 24)
            hl.addWidget(self.pages[key])
            sc.setWidget(holder)
            self.stack.addWidget(sc)
        v.addWidget(self.stack, 1)
        h.addWidget(content, 1)
        self.setCentralWidget(root)
        self.toast_label = Toast(root)
        if old is not None:
            old.deleteLater()
        self.go(self._page)
        dark_title_bar(self, theme.current().name == "dark")

    def _sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(224)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(16, 22, 16, 18)
        lay.setSpacing(4)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(icons.logo_pixmap(34))
        brand.addWidget(logo)
        bt = QVBoxLayout()
        bt.setSpacing(0)
        bt.addWidget(label("Echoz", "brand"))
        bt.addWidget(label(f"v{__version__}", "faint"))
        brand.addLayout(bt)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(22)

        self.nav = QButtonGroup(self)
        self.nav_buttons = {}
        for key, ic in PAGES:
            b = QPushButton(tr(f"nav.{key}"))
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setIcon(icons.icon(ic, theme.current().text2, 19))
            b.setIconSize(QSize(19, 19))
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.nav.addButton(b)
            self.nav_buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        hint = label(tr("tray.still_running") if self.c.settings["close_to_tray"] else "", "faint", wrap=True)
        lay.addWidget(hint)
        return side

    def go(self, key: str):
        self._page = key
        idx = [k for k, _ in PAGES].index(key)
        self.stack.setCurrentIndex(idx)
        for k, b in self.nav_buttons.items():
            b.setChecked(k == key)
            ic = dict(PAGES)[k]
            b.setIcon(icons.icon(ic, theme.current().accent if k == key else theme.current().text2, 19))
        self._update_meters()

    def refresh_updates(self):
        card = getattr(self.pages.get("settings"), "updates_card", None)
        if card is not None:
            card.refresh()

    def toast(self, text: str):
        self.toast_label.show_text(text)

    # -- eventos -------------------------------------------------------------------
    def _settings_changed(self, what: str):
        if what in ("theme", "accent", "sync_accent", "language", "all"):
            set_language(self.c.settings["language"])
            apply_theme(QApplication.instance(), self.c.settings)
            QTimer.singleShot(0, self.build)
            self.c.state_changed.emit()

    def _update_meters(self):
        self.c.audio.set_meters(self.isVisible() and not self.isMinimized() and self._page in METER_PAGES)

    def showEvent(self, e):
        super().showEvent(e)
        self._update_meters()
        self.c.audio.refresh()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._update_meters()

    def changeEvent(self, e):
        super().changeEvent(e)
        self._update_meters()

    def closeEvent(self, e):
        if self.c.settings["close_to_tray"]:
            e.ignore()
            self.hide()
            if not self._told_tray and hasattr(self, "tray") and self.tray is not None:
                self._told_tray = True
                self.tray.showMessage("Echoz", tr("tray.still_running"), icons.logo_icon(), 2500)
        else:
            e.accept()
            self._quit_app()

    def bring_to_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
