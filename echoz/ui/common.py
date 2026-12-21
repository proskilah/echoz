"""Piezas compartidas por las páginas: captura de teclas y barra de estado."""

from __future__ import annotations

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from echoz.i18n import tr
from echoz.ui import theme
from echoz.ui.widgets import AppIcon, KeyChip, ToggleSwitch, label


class CaptureManager(QObject):
    """Coordina la captura de una tecla nueva (solo una a la vez)."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        self._chip: KeyChip | None = None
        self._done = None
        controller.capture_done.connect(self._finished)

    def begin(self, chip: KeyChip, on_result):
        if self._chip is not None:
            self.c.cancel_capture()
        self._chip = chip
        self._done = on_result
        chip.set_capturing(True)
        self.c.start_capture()

    def _finished(self, text: str):
        chip, done = self._chip, self._done
        self._chip = self._done = None
        if chip is not None:
            chip.set_capturing(False)
        if text and done:
            done(text)


class StatusHero(QFrame):
    """Tarjeta superior: interruptor principal, app controlada y estado."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(16)

        self.switch = ToggleSwitch(controller.enabled)
        self.switch.setFixedSize(52, 28)
        self.switch.toggled.connect(lambda on: controller.set_enabled(on))
        lay.addWidget(self.switch)

        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.title = label("", "h2")
        self.sub = label("", "muted", wrap=True)
        texts.addWidget(self.title)
        texts.addWidget(self.sub)
        lay.addLayout(texts, 1)

        self.focus_pill = label(tr("state.focus"), "pillWarn")
        self.hook_pill = label(tr("state.hook_error"), "pillDanger")
        self.mic_pill = label(tr("state.mic_muted"), "pillDanger")
        self.mic_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_pill.mousePressEvent = lambda _e: controller.set_mic(False, "ui")
        lay.addWidget(self.hook_pill)
        lay.addWidget(self.mic_pill)
        lay.addWidget(self.focus_pill)

        self.app_box = QFrame()
        ab = QHBoxLayout(self.app_box)
        ab.setContentsMargins(0, 0, 0, 0)
        ab.setSpacing(10)
        self.app_icon = AppIcon(34)
        at = QVBoxLayout()
        at.setSpacing(0)
        self.app_caption = label(tr("state.selected"), "faint")
        self.app_name = label("", "h3")
        at.addWidget(self.app_caption)
        at.addWidget(self.app_name)
        ab.addWidget(self.app_icon)
        ab.addLayout(at)
        self.app_pct = label("", "pct")
        ab.addSpacing(6)
        ab.addWidget(self.app_pct)
        lay.addWidget(self.app_box)

        controller.state_changed.connect(self.refresh)
        controller.apps_changed.connect(self.refresh)
        controller.settings_changed.connect(self._on_settings)
        controller.volume_changed.connect(self._on_volume)
        self.refresh()

    def _on_volume(self, app_id, _vol, _muted):
        if app_id == self.c.selected:
            self.refresh()

    def _on_settings(self, _what):
        self.refresh()

    def refresh(self):
        c = self.c
        self.switch.blockSignals(True)
        self.switch.setChecked(c.enabled)
        self.switch.blockSignals(False)
        key = c.toggle_key_text()
        if c.enabled:
            self.title.setText(tr("state.on"))
            self.sub.setText(tr("state.on.sub", key=key) if key else "")
        else:
            self.title.setText(tr("state.off"))
            self.sub.setText(tr("state.off.sub", key=key) if key else tr("state.off.nokey"))
        name = "hero" if not c.enabled else "heroOn"
        if self.objectName() != name:
            self.setObjectName(name)
            self.style().unpolish(self)
            self.style().polish(self)
        self.focus_pill.setVisible(c.focus)
        self.hook_pill.setVisible(not c.hook_ok)
        self.mic_pill.setVisible(bool(c.mic_muted))
        if c.selected:
            self.app_box.show()
            self.app_icon.set_app(c.selected, c.app_name(c.selected))
            self.app_name.setText(c.app_name(c.selected))
            a = c.apps.get(c.selected)
            if a is None:
                self.app_pct.setText("—")
            elif a.muted:
                self.app_pct.setText(tr("osd.muted"))
            else:
                self.app_pct.setText(f"{round(a.volume * 100)}%")
            self.app_pct.setStyleSheet(f"color: {theme.current().accent};" if c.enabled else "")
        else:
            self.app_box.hide()


def section_title(title: str, subtitle: str = "") -> QVBoxLayout:
    lay = QVBoxLayout()
    lay.setSpacing(2)
    lay.setContentsMargins(2, 8, 0, 2)
    t = QLabel(title)
    t.setObjectName("h2")
    lay.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setObjectName("faint")
        s.setWordWrap(True)
        lay.addWidget(s)
    return lay
