"""Página Atajos."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QVBoxLayout, QWidget

from echoz.core.audio import SYSTEM_ID
from echoz.i18n import tr
from echoz.ui import icons
from echoz.ui.app_icons import provider
from echoz.ui.widgets import (
    Card, KeyChip, PageHeader, Segmented, SettingRow, ToggleSwitch, divider, icon_button, label,
)

GROUPS = [
    ("hk.group.general", ["toggle", "focus", "mute"]),
    ("hk.group.volume", ["volume_up", "volume_down"]),
    ("hk.group.apps", ["next_app", "prev_app"]),
    ("hk.group.media", ["media_play_pause", "media_next", "media_prev"]),
]


class HotkeysPage(QWidget):
    def __init__(self, controller, capture, parent=None):
        super().__init__(parent)
        self.c = controller
        self.capture = capture
        self.chips: dict[str, KeyChip] = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(PageHeader(tr("hk.title"), tr("hk.sub")))

        for gkey, actions in GROUPS:
            card = Card()
            card.lay.addWidget(_group_title(tr(gkey)))
            for i, action in enumerate(actions):
                if i:
                    card.lay.addWidget(divider())
                chip = KeyChip(controller.settings["hotkeys"].get(action))
                chip.requested.connect(lambda a=action, ch=chip: self._capture(a, ch))
                chip.cleared.connect(lambda a=action: self._set(a, None))
                clear = icon_button("x", tr("hk.clear"), 15)
                clear.clicked.connect(lambda _=False, a=action: self._set(a, None))
                ctl = QWidget()
                cl = QHBoxLayout(ctl)
                cl.setContentsMargins(0, 0, 0, 0)
                cl.setSpacing(4)
                cl.addWidget(chip)
                cl.addWidget(clear)
                self.chips[action] = chip
                card.lay.addWidget(SettingRow(tr(f"hk.{action}"), tr(f"hk.{action}.d"), ctl))
            if gkey == "hk.group.media":
                card.lay.addWidget(divider())
                self.media_combo = QComboBox()
                self.media_combo.setMinimumWidth(260)
                self._fill_media_combo()
                self.media_combo.activated.connect(self._media_target)
                card.lay.addWidget(SettingRow(tr("hk.media_target"), "", self.media_combo))
            if gkey == "hk.group.volume":
                card.lay.addWidget(divider())
                seg = Segmented([("2", "2 %"), ("5", "5 %"), ("10", "10 %")], str(controller.settings["volume_step"]))
                seg.changed.connect(lambda v: controller.update("", "volume_step", int(v)))
                card.lay.addWidget(SettingRow(tr("hk.step"), tr("hk.step.d"), seg))
            lay.addWidget(card)

        card = Card()
        sw = ToggleSwitch(controller.settings["suppress_keys"])
        sw.toggled.connect(lambda on: controller.update("", "suppress_keys", on))
        card.lay.addWidget(SettingRow(tr("hk.suppress"), tr("hk.suppress.d"), sw))
        lay.addWidget(card)
        lay.addStretch(1)

        controller.settings_changed.connect(self._refresh)
        controller.apps_changed.connect(self._fill_media_combo)

    def _capture(self, action, chip):
        self.capture.begin(chip, lambda text: self._set(action, text))

    def _set(self, action, text):
        moved = self.c.set_hotkey(action, text)
        if moved:
            self.window().toast(tr("hk.inuse", who=moved))

    def _refresh(self, what):
        if what in ("hotkeys", "apps"):
            for action, chip in self.chips.items():
                chip.set_binding(self.c.settings["hotkeys"].get(action))

    def _fill_media_combo(self):
        combo = self.media_combo
        current = self.c.settings["media"]["target"]
        ids = [a["id"] for a in self.c.settings["apps"]]
        ids += [a for a in self.c.apps if a not in ids and a != SYSTEM_ID]
        if current != "auto" and current not in ids:
            ids.append(current)
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(icons.icon("sparkles", size=16), tr("hk.media_target.auto"), "auto")
        for app_id in ids:
            combo.addItem(QIcon(provider().pixmap(app_id, 16, self.c.app_name(app_id))), self.c.app_name(app_id), app_id)
        idx = combo.findData(current)
        combo.setCurrentIndex(max(0, idx))
        combo.blockSignals(False)

    def _media_target(self, idx):
        self.c.update("media", "target", self.media_combo.itemData(idx))


def _group_title(text):
    lb = label(text, "h2")
    lb.setAlignment(Qt.AlignmentFlag.AlignLeft)
    return lb
