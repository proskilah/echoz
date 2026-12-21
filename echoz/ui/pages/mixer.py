"""Página Mezclador: volumen de cada app, tecla para seleccionarla y estado en vivo."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QInputDialog, QMenu, QPushButton, QSizePolicy, QSlider,
    QVBoxLayout, QWidget,
)

from echoz.config import app_id_from_name
from echoz.core.audio import SYSTEM_ID
from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import provider
from echoz.ui.common import section_title
from echoz.ui.widgets import AppIcon, KeyChip, LevelMeter, PageHeader, icon_button, label


def _retain(w):
    """Mantener el hueco aunque el widget esté oculto (alinea todas las filas)."""
    sp = w.sizePolicy()
    sp.setRetainSizeWhenHidden(True)
    w.setSizePolicy(sp)


class AppCard(QFrame):
    clicked = Signal(str)

    def __init__(self, page, app_id: str):
        super().__init__()
        self.page = page
        self.c = page.c
        self.app_id = app_id
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 14, 12)
        lay.setSpacing(14)

        self.icon = AppIcon(40)
        lay.addWidget(self.icon)

        info = QVBoxLayout()
        info.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = label("", "h3")
        self.badge = label(tr("state.selected"), "pillAccent")
        top.addWidget(self.name)
        top.addWidget(self.badge)
        top.addStretch(1)
        info.addLayout(top)
        self.sub = label("", "faint")
        info.addWidget(self.sub)
        self.meter = LevelMeter(4)
        info.addWidget(self.meter)
        box = QWidget()
        box.setLayout(info)
        box.setFixedWidth(250)
        box.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(box)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.valueChanged.connect(self._slider_moved)
        lay.addWidget(self.slider, 1)

        self.pct = label("", "pct")
        self.pct.setFixedWidth(46)
        self.pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.pct)

        self.mute_btn = icon_button("volume", tr("mixer.mute"), 18)
        self.mute_btn.clicked.connect(lambda: self.c.toggle_mute(self.app_id, "ui"))
        lay.addWidget(self.mute_btn)

        self.key = KeyChip(None, empty_text=tr("mixer.key"))
        _retain(self.key)
        self.key.setToolTip(tr("mixer.key.tip"))
        self.key.requested.connect(self._capture)
        self.key.cleared.connect(lambda: self.page.set_app_key(self.app_id, None))
        lay.addWidget(self.key)

        self.pin_btn = icon_button("pin", tr("mixer.pin"), 17)
        _retain(self.pin_btn)
        self.pin_btn.clicked.connect(self._toggle_pin)
        lay.addWidget(self.pin_btn)

        self.more = icon_button("more", "", 18)
        self.more.clicked.connect(self._menu)
        lay.addWidget(self.more)

        self._dragging_value = None
        self._send_timer = QTimer(self)
        self._send_timer.setSingleShot(True)
        self._send_timer.setInterval(25)
        self._send_timer.timeout.connect(self._send_volume)

    # -- datos ---------------------------------------------------------------
    def update_from(self, name, audio, pinned_cfg, selected):
        self.name.setText(name)
        self.icon.set_app(self.app_id, name)
        self.badge.setVisible(selected)
        obj = "cardSelected" if selected else "card"
        if self.objectName() != obj:
            self.setObjectName(obj)
            self.style().unpolish(self)
            self.style().polish(self)
        running = audio is not None
        self.slider.setEnabled(running)
        self.mute_btn.setEnabled(running)
        if running:
            devs = audio.devices
            dev_txt = " · ".join(d.replace("SteelSeries ", "") for d in devs[:2])
            self.sub.setText(dev_txt or "")
            self.set_volume(audio.volume, audio.muted)
        else:
            self.sub.setText(tr("mixer.not_running"))
            self.pct.setText("—")
            self.meter.set_value(0)
        pinned = pinned_cfg is not None
        self.key.setVisible(self.app_id != SYSTEM_ID)
        self.key.set_binding(pinned_cfg.get("hotkey") if pinned else None)
        self.pin_btn.setIcon(icons.icon("pin", theme.current().accent if pinned else theme.current().text3, 17))
        self.pin_btn.setToolTip(tr("mixer.unpin") if pinned else tr("mixer.pin"))
        self.pin_btn.setVisible(self.app_id != SYSTEM_ID)

    def set_volume(self, vol: float, muted: bool):
        if not self.slider.isSliderDown():
            self.slider.blockSignals(True)
            self.slider.setValue(round(vol * 100))
            self.slider.blockSignals(False)
        self.pct.setText(f"{round(vol * 100)}%")
        self.pct.setStyleSheet(f"color: {theme.current().text3};" if muted else "")
        pal = theme.current()
        self.mute_btn.setIcon(icons.icon("volume_off" if muted else "volume", pal.danger if muted else pal.text2, 18))
        self.mute_btn.setToolTip(tr("mixer.unmute") if muted else tr("mixer.mute"))

    # -- interacción -----------------------------------------------------------
    def _slider_moved(self, v):
        self.pct.setText(f"{v}%")
        self._dragging_value = v / 100
        if not self._send_timer.isActive():
            self._send_timer.start()

    def _send_volume(self):
        if self._dragging_value is not None:
            self.c.set_app_volume(self.app_id, self._dragging_value)
            self._dragging_value = None

    def _capture(self):
        self.page.capture.begin(self.key, lambda text: self.page.set_app_key(self.app_id, text))

    def _toggle_pin(self):
        if self.c.settings.app(self.app_id):
            self.c.unpin_app(self.app_id)
        else:
            self.c.pin_app(self.app_id)

    def _menu(self):
        m = QMenu(self)
        if self.c.settings.app(self.app_id):
            m.addAction(icons.icon("pin_off", size=16), tr("mixer.unpin"), lambda: self.c.unpin_app(self.app_id))
        elif self.app_id != SYSTEM_ID:
            m.addAction(icons.icon("pin", size=16), tr("mixer.pin"), lambda: self.c.pin_app(self.app_id))
        m.addSeparator()
        m.addAction(icons.icon("image", size=16), tr("mixer.change_icon"), self._choose_icon)
        reset = m.addAction(icons.icon("reset", size=16), tr("mixer.reset_icon"), self._reset_icon)
        reset.setEnabled(provider().custom_path(self.app_id).exists())
        m.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def _choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("common.icon.choose"), "",
                                              f"{tr('common.images')} (*.png *.jpg *.jpeg *.ico *.bmp)")
        if path and provider().set_custom(self.app_id, path):
            self.page.icons_changed()

    def _reset_icon(self):
        provider().reset_custom(self.app_id)
        self.page.icons_changed()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.app_id)
        super().mousePressEvent(e)


class MixerPage(QWidget):
    def __init__(self, controller, capture, parent=None):
        super().__init__(parent)
        self.c = controller
        self.capture = capture
        self.cards: dict[str, AppCard] = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(PageHeader(tr("mixer.title"), tr("mixer.sub")), 1)
        add = QPushButton(tr("mixer.add"))
        add.setIcon(icons.icon("plus", size=16))
        add.clicked.connect(self._add_by_name)
        head.addWidget(add, 0, Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(head)

        self.pinned_head = section_title(tr("mixer.pinned"), tr("mixer.pinned.sub"))
        lay.addLayout(self.pinned_head)
        self.pinned_box = QVBoxLayout()
        self.pinned_box.setSpacing(8)
        lay.addLayout(self.pinned_box)

        self.others_head = section_title(tr("mixer.others"), tr("mixer.others.sub"))
        lay.addLayout(self.others_head)
        self.others_box = QVBoxLayout()
        self.others_box.setSpacing(8)
        lay.addLayout(self.others_box)
        self.empty = label(tr("mixer.empty"), "muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setMinimumHeight(80)
        lay.addWidget(self.empty)
        lay.addStretch(1)

        controller.apps_changed.connect(self.rebuild)
        controller.state_changed.connect(self.rebuild)
        controller.settings_changed.connect(self._on_settings)
        controller.volume_changed.connect(self._on_volume)
        controller.levels.connect(self._on_levels)
        self.rebuild()

    def _on_settings(self, what):
        if what in ("apps", "hotkeys"):
            self.rebuild()

    def _set_section_visible(self, layout, visible):
        for i in range(layout.count()):
            w = layout.itemAt(i).widget()
            if w:
                w.setVisible(visible)

    def rebuild(self):
        c = self.c
        pinned = [a["id"] for a in c.settings["apps"]]
        others = sorted((a for a in c.apps if a not in pinned),
                        key=lambda x: (x == SYSTEM_ID, c.app_name(x).lower()))
        wanted = pinned + others
        for app_id in list(self.cards):
            if app_id not in wanted:
                self.cards.pop(app_id).deleteLater()
        for box in (self.pinned_box, self.others_box):
            while box.count():
                box.takeAt(0)
        for app_id in wanted:
            card = self.cards.get(app_id)
            if card is None:
                card = AppCard(self, app_id)
                card.clicked.connect(self._select)
                self.cards[app_id] = card
            card.update_from(c.app_name(app_id), c.apps.get(app_id), c.settings.app(app_id), app_id == c.selected)
            (self.pinned_box if app_id in pinned else self.others_box).addWidget(card)
        self._set_section_visible(self.pinned_head, bool(pinned))
        self._set_section_visible(self.others_head, bool(others))
        self.empty.setVisible(not wanted)

    def _select(self, app_id):
        self.c.select_app(app_id, notify=False)

    def _on_volume(self, app_id, vol, muted):
        card = self.cards.get(app_id)
        if card:
            card.set_volume(vol, muted)

    def _on_levels(self, levels: dict):
        for app_id, card in self.cards.items():
            a = self.c.apps.get(app_id)
            card.meter.set_value(0.0 if (a is None or a.muted) else levels.get(app_id, 0.0))

    def set_app_key(self, app_id, text):
        moved = self.c.set_app_hotkey(app_id, text)
        if moved:
            self.window().toast(tr("hk.inuse", who=moved))

    def icons_changed(self):
        provider()._cache.clear()
        self.rebuild()
        self.c.state_changed.emit()

    def _add_by_name(self):
        text, ok = QInputDialog.getText(self, tr("mixer.add"), tr("mixer.add.prompt"))
        if ok and app_id_from_name(text):
            app_id = app_id_from_name(text)
            self.c.settings.pin_app(app_id, text.strip().replace(".exe", "").replace(".EXE", ""))
            self.c.pin_app(app_id)

