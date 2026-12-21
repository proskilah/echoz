"""Página Mezclador: volumen de cada app, tecla para seleccionarla y estado en vivo."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
import time

from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QPushButton, QSizePolicy, QSlider, QVBoxLayout,
    QWidget,
)

from echoz.config import app_id_from_name
from echoz.core.audio import SYSTEM_ID
from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import provider
from echoz.ui.common import section_title
from echoz.ui.icon_picker import IconPicker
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
        _retain(self.meter)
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
        _retain(self.slider)
        lay.addWidget(self.slider, 1)

        self.pct = label("", "pct")
        self.pct.setFixedWidth(46)
        _retain(self.pct)
        self.pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.pct)

        self.mute_btn = icon_button("volume", tr("mixer.mute"), 18)
        self.mute_btn.clicked.connect(lambda: self.c.toggle_mute(self.app_id, "ui"))
        _retain(self.mute_btn)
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
        for w in (self.slider, self.mute_btn, self.meter, self.pct):
            w.setVisible(running)
        if running:
            devs = audio.devices
            dev_txt = " · ".join(d.replace("SteelSeries ", "") for d in devs[:2])
            self.sub.setText(dev_txt or "")
            self.set_volume(audio.volume, audio.muted)
        else:
            seen = self.c.history.apps.get(self.app_id, {}).get("last_seen")
            if seen:
                self.sub.setText(f"{tr('mixer.closed')} · {tr('mixer.last_seen', when=_when(seen))}")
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
        if self.app_id != SYSTEM_ID:
            auto = m.addAction(icons.icon("bolt", size=16), tr("mixer.auto_enable"))
            auto.setCheckable(True)
            auto.setChecked(self.c.auto_enable_has(self.app_id))
            auto.toggled.connect(lambda on: self.c.set_auto_enable_app(self.app_id, on))
        m.addSeparator()
        m.addAction(icons.icon("image", size=16), tr("mixer.change_icon"), self._choose_icon)
        reset = m.addAction(icons.icon("reset", size=16), tr("mixer.reset_icon"), self._reset_icon)
        reset.setEnabled(provider().custom_path(self.app_id).exists() or provider().auto_path(self.app_id).exists())
        if self.app_id in self.c.history.apps and self.app_id not in self.c.apps:
            m.addSeparator()
            m.addAction(icons.icon("trash", size=16), tr("mixer.forget"), lambda: self.c.forget_app(self.app_id))
        m.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def _choose_icon(self):
        IconPicker(self.app_id, self.c.app_name(self.app_id), self.window()).exec()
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
        # Detectadas antes (historial)
        self.hist_head = section_title(tr("mixer.history"), tr("mixer.history.sub"))
        lay.addLayout(self.hist_head)
        hist_bar = QHBoxLayout()
        self.hist_toggle = QPushButton()
        self.hist_toggle.setIcon(icons.icon("history", size=16))
        self.hist_toggle.setCheckable(True)
        self.hist_toggle.toggled.connect(self._toggle_history)
        self.hist_search = QLineEdit()
        self.hist_search.setPlaceholderText(tr("mixer.search"))
        self.hist_search.setClearButtonEnabled(True)
        self.hist_search.textChanged.connect(lambda _: self.rebuild())
        self.hist_search.setMaximumWidth(280)
        self.hist_search.hide()
        hist_bar.addWidget(self.hist_toggle)
        hist_bar.addWidget(self.hist_search)
        hist_bar.addStretch(1)
        self.hist_bar = QWidget()
        self.hist_bar.setLayout(hist_bar)
        lay.addWidget(self.hist_bar)
        self.hist_box = QVBoxLayout()
        self.hist_box.setSpacing(8)
        lay.addLayout(self.hist_box)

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
        provider().changed.connect(self._icon_changed)
        self._icon_timer = QTimer(self)
        self._icon_timer.setSingleShot(True)
        self._icon_timer.setInterval(150)
        self._icon_timer.timeout.connect(self.rebuild)
        self.rebuild()

    def _on_settings(self, what):
        if what in ("apps", "hotkeys"):
            self.rebuild()

    def _set_section_visible(self, layout, visible):
        for i in range(layout.count()):
            w = layout.itemAt(i).widget()
            if w:
                w.setVisible(visible)

    def _toggle_history(self, on):
        self.hist_search.setVisible(on)
        if not on:
            self.hist_search.clear()
        self.rebuild()

    def _history_ids(self, pinned) -> list[str]:
        c = self.c
        ids = [a for a in c.history.ids_by_recency() if a not in pinned and a not in c.apps]
        q = self.hist_search.text().strip().lower()
        if q:
            ids = [a for a in ids if q in a or q in c.app_name(a).lower()]
        return ids

    def rebuild(self):
        c = self.c
        pinned = [a["id"] for a in c.settings["apps"]]
        others = sorted((a for a in c.apps if a not in pinned),
                        key=lambda x: (x == SYSTEM_ID, c.app_name(x).lower()))
        hist_all = self._history_ids(pinned)
        show_hist = self.hist_toggle.isChecked()
        hist = hist_all[:60] if show_hist else []
        wanted = pinned + others + hist
        for app_id in list(self.cards):
            if app_id not in wanted:
                self.cards.pop(app_id).deleteLater()
        for box in (self.pinned_box, self.others_box, self.hist_box):
            while box.count():
                box.takeAt(0)
        for app_id in wanted:
            card = self.cards.get(app_id)
            if card is None:
                card = AppCard(self, app_id)
                card.clicked.connect(self._select)
                self.cards[app_id] = card
            card.update_from(c.app_name(app_id), c.apps.get(app_id), c.settings.app(app_id), app_id == c.selected)
            box = self.pinned_box if app_id in pinned else (self.others_box if app_id in c.apps else self.hist_box)
            box.addWidget(card)
        self._set_section_visible(self.pinned_head, bool(pinned))
        self._set_section_visible(self.others_head, bool(others))
        n_hist = len([a for a in c.history.ids_by_recency() if a not in pinned and a not in c.apps])
        self._set_section_visible(self.hist_head, n_hist > 0)
        self.hist_bar.setVisible(n_hist > 0)
        self.hist_toggle.setText(tr("mixer.history.hide") if show_hist else tr("mixer.history.show", n=n_hist))
        self.empty.setVisible(not (pinned or others))

    def _icon_changed(self, _app_id):
        if not self._icon_timer.isActive():
            self._icon_timer.start()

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
        provider().invalidate_all()
        self.rebuild()
        self.c.state_changed.emit()

    def _add_by_name(self):
        text, ok = QInputDialog.getText(self, tr("mixer.add"), tr("mixer.add.prompt"))
        if ok and app_id_from_name(text):
            app_id = app_id_from_name(text)
            self.c.settings.pin_app(app_id, text.strip().replace(".exe", "").replace(".EXE", ""))
            self.c.pin_app(app_id)



def _when(ts: float) -> str:
    days = int((time.time() - float(ts)) // 86400)
    if days <= 0:
        return tr("when.today")
    if days == 1:
        return tr("when.yesterday")
    return tr("when.days", n=days)
