"""Página Pantalla (OSD) con vista previa en directo."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from echoz.core import win32
from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.osd import OsdView, osd_scale
from echoz.ui.widgets import Card, PageHeader, Segmented, SettingRow, ToggleSwitch, ValueSlider, divider, label


class DisplayPage(QWidget):
    def __init__(self, controller, osd_window, parent=None):
        super().__init__(parent)
        self.c = controller
        self.osd_window = osd_window
        o = controller.settings["osd"]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(PageHeader(tr("osd.title"), tr("osd.sub")))

        # Vista previa
        prev = Card(padding=(18, 22, 18, 22))
        sample_app = controller.selected or next(iter(controller.apps), None) or "spotify"
        self.preview = OsdView({"kind": "volume", "app": sample_app, "name": controller.app_name(sample_app),
                                "volume": 0.45, "muted": False}, osd_scale(o["size"]))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.preview)
        row.addStretch(1)
        prev.lay.addLayout(row)
        test = QPushButton(tr("osd.test"))
        test.setObjectName("primary")
        test.setCursor(Qt.CursorShape.PointingHandCursor)
        test.clicked.connect(self._test)
        prev.lay.addWidget(test, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(prev)

        card = Card()
        sw = ToggleSwitch(o["enabled"])
        sw.toggled.connect(lambda on: controller.update("osd", "enabled", on))
        card.lay.addWidget(SettingRow(tr("osd.enable"), "", sw))
        card.lay.addWidget(divider())
        pos = Segmented([("top", tr("osd.pos.top")), ("center", tr("osd.pos.center")), ("bottom", tr("osd.pos.bottom"))], o["position"])
        pos.changed.connect(lambda v: (controller.update("osd", "position", v), self._test()))
        card.lay.addWidget(SettingRow(tr("osd.position"), "", pos))
        size = Segmented([("small", tr("osd.size.small")), ("normal", tr("osd.size.normal")), ("large", tr("osd.size.large"))], o["size"])
        size.changed.connect(self._size)
        card.lay.addWidget(SettingRow(tr("osd.size"), "", size))
        card.lay.addWidget(divider())
        card.lay.addWidget(label(tr("osd.opacity"), "h3"))
        op = ValueSlider(0.3, 1.0, o["opacity"], lambda v: f"{round(v * 100)} %")
        op.value_committed.connect(lambda v: controller.update("osd", "opacity", round(v, 2)))
        card.lay.addWidget(op)
        card.lay.addWidget(label(tr("osd.duration"), "h3"))
        du = ValueSlider(0.6, 5.0, o["duration"], lambda v: f"{v:.1f} s", steps=44)
        du.value_committed.connect(lambda v: controller.update("osd", "duration", round(v, 1)))
        card.lay.addWidget(du)
        scr = Segmented([("active", tr("osd.screen.active")), ("primary", tr("osd.screen.primary"))],
                        o.get("screen", "active"))
        scr.changed.connect(lambda v: controller.update("osd", "screen", v))
        card.lay.addWidget(SettingRow(tr("osd.screen"), tr("osd.screen.d"), scr))
        card.lay.addWidget(divider())
        ss = ToggleSwitch(o["show_state"])
        ss.toggled.connect(lambda on: controller.update("osd", "show_state", on))
        card.lay.addWidget(SettingRow(tr("osd.show_state"), "", ss))
        card.lay.addWidget(divider())
        ht = ToggleSwitch(o.get("hide_while_typing", True))
        ht.toggled.connect(lambda on: controller.update("osd", "hide_while_typing", on))
        card.lay.addWidget(SettingRow(tr("osd.hide_typing"), tr("osd.hide_typing.d"), ht))
        lay.addWidget(card)

        # Avisos multimedia (cada uno es opcional)
        media = Card()
        media.lay.addWidget(label(tr("osd.notifications"), "h2"))
        st = ToggleSwitch(o["show_track"])
        st.toggled.connect(lambda on: controller.update("osd", "show_track", on))
        media.lay.addWidget(SettingRow(tr("osd.show_track"), tr("osd.show_track.d"), st))
        media.lay.addWidget(divider())
        sp = ToggleSwitch(o.get("show_playback", True))
        sp.toggled.connect(lambda on: controller.update("osd", "show_playback", on))
        media.lay.addWidget(SettingRow(tr("osd.show_playback"), "", sp))
        media.lay.addWidget(divider())
        sm = ToggleSwitch(o.get("show_mic", True))
        sm.toggled.connect(lambda on: controller.update("osd", "show_mic", on))
        media.lay.addWidget(SettingRow(tr("osd.show_mic"), "", sm))
        ex = QHBoxLayout()
        ex.setSpacing(12)
        name = controller.app_name(sample_app)
        self.track_preview = _ClickableOsd({"kind": "track", "app": sample_app, "name": name,
                                            "title": "Blinding Lights", "artist": "The Weeknd"}, osd_window)
        self.play_preview = _ClickableOsd({"kind": "playback", "app": sample_app, "name": name, "playing": False,
                                           "title": "Blinding Lights", "artist": "The Weeknd"}, osd_window)
        for v in (self.track_preview, self.play_preview):
            ex.addWidget(v)
        ex.addStretch(1)
        media.lay.addLayout(ex)
        lay.addWidget(media)

        # Color de acento
        acc = Card()
        acc.lay.addWidget(label(tr("osd.accent"), "h2"))
        sw_row = QHBoxLayout()
        sw_row.setSpacing(10)
        for col in theme.ACCENT_PRESETS:
            b = QPushButton()
            b.setObjectName("swatch")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            sel = col.lower() == controller.settings["accent"].lower() and not controller.settings["sync_accent"]
            border = theme.current().text if sel else "transparent"
            b.setStyleSheet(f"QPushButton#swatch {{ background: {col}; border: 2px solid {border}; }}")
            b.clicked.connect(lambda _=False, c=col: self._accent(c))
            sw_row.addWidget(b)
        custom = QPushButton()
        custom.setObjectName("swatch")
        custom.setIcon(icons.icon("plus", size=14))
        custom.setCursor(Qt.CursorShape.PointingHandCursor)
        custom.clicked.connect(self._custom_accent)
        sw_row.addWidget(custom)
        sw_row.addStretch(1)
        acc.lay.addLayout(sw_row)
        sync = ToggleSwitch(controller.settings["sync_accent"])
        sync.setEnabled(win32.IS_WINDOWS)
        sync.toggled.connect(lambda on: controller.update("", "sync_accent", on))
        acc.lay.addWidget(SettingRow(tr("osd.sync"), "", sync))
        lay.addWidget(acc)
        lay.addStretch(1)

    def _size(self, v):
        self.c.update("osd", "size", v)
        self.preview.set_scale(osd_scale(v))
        self._test()

    def _accent(self, col):
        self.c.settings.data["sync_accent"] = False
        self.c.update("", "accent", col)

    def _custom_accent(self):
        col = QColorDialog.getColor(QColor(self.c.settings["accent"]), self)
        if col.isValid():
            self._accent(col.name())

    def _test(self):
        self.osd_window.show_data(dict(self.preview.data), force=True)


class _ClickableOsd(OsdView):
    """Vista previa que, al hacer clic, muestra ese aviso de verdad."""

    def __init__(self, data, osd_window):
        super().__init__(data)
        self.osd_window = osd_window
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("osd.test"))

    def mousePressEvent(self, _e):
        self.osd_window.show_data(dict(self.data), force=True)
