"""Página Ducking, rediseñada para que se entienda de un vistazo:

  [Discord]  ──habla──▶  baja  [Spotify]  al 30 %

con un medidor de voz en directo que muestra la sensibilidad.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMenu, QPushButton, QVBoxLayout, QWidget

from echoz.core.audio import SYSTEM_ID
from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import provider
from echoz.ui.widgets import (
    Card, LevelMeter, PageHeader, SettingRow, ToggleSwitch, ValueSlider, divider, icon_button, label,
)


class AppChips(QWidget):
    """Lista editable de apps (chips con icono)."""

    changed = Signal(list)

    def __init__(self, controller, apps: list[str], parent=None):
        super().__init__(parent)
        self.c = controller
        self.apps = list(apps)
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(6)
        self._build()

    def set_apps(self, apps):
        self.apps = list(apps)
        self._build()

    def _build(self):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for app_id in self.apps:
            chip = QFrame()
            chip.setObjectName("card")
            chip.setStyleSheet(f"#card {{ border-radius: 17px; background: {theme.current().surface2}; }}")
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(6, 4, 4, 4)
            cl.setSpacing(6)
            ic = label("")
            ic.setPixmap(provider().pixmap(app_id, 22, self.c.app_name(app_id)))
            cl.addWidget(ic)
            cl.addWidget(label(self.c.app_name(app_id), "h3"))
            x = icon_button("x", "", 13)
            x.setFixedSize(24, 24)
            x.clicked.connect(lambda _=False, a=app_id: self._remove(a))
            cl.addWidget(x)
            self.lay.addWidget(chip)
        add = QPushButton(tr("dk.add"))
        add.setIcon(icons.icon("plus", size=15))
        add.setObjectName("ghost")
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.clicked.connect(lambda: self._menu(add))
        self.lay.addWidget(add)
        self.lay.addStretch(1)

    def _menu(self, anchor):
        m = QMenu(self)
        ids = [a["id"] for a in self.c.settings["apps"]] + list(self.c.apps)
        seen = set()
        for app_id in ids:
            if app_id in seen or app_id in self.apps or app_id == SYSTEM_ID:
                continue
            seen.add(app_id)
            m.addAction(QIcon(provider().pixmap(app_id, 16, self.c.app_name(app_id))), self.c.app_name(app_id),
                        lambda a=app_id: self._add(a))
        if not seen:
            m.addAction(tr("mixer.empty")).setEnabled(False)
        m.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _add(self, app_id):
        self.apps.append(app_id)
        self._build()
        self.changed.emit(self.apps)

    def _remove(self, app_id):
        self.apps = [a for a in self.apps if a != app_id]
        self._build()
        self.changed.emit(self.apps)


class DuckingPage(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        d = controller.settings["ducking"]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(PageHeader(tr("dk.title"), tr("dk.sub")))

        # --- Tarjeta principal: la "frase" ---
        main = Card()
        top = QHBoxLayout()
        self.enable = ToggleSwitch(d["enabled"])
        self.enable.toggled.connect(lambda on: self._set("enabled", on))
        top.addWidget(self.enable)
        top.addWidget(label(tr("dk.enable"), "h2"))
        top.addStretch(1)
        self.state = label("", "pill")
        top.addWidget(self.state)
        main.lay.addLayout(top)
        main.lay.addWidget(divider())

        flow = QHBoxLayout()
        flow.setSpacing(18)
        col_v = QVBoxLayout()
        col_v.setSpacing(6)
        col_v.addLayout(_icon_title("mic", tr("dk.voice")))
        col_v.addWidget(label(tr("dk.voice.d"), "faint"))
        self.voice = AppChips(controller, d["voice_apps"])
        self.voice.changed.connect(lambda v: self._set("voice_apps", v))
        col_v.addWidget(self.voice)
        flow.addLayout(col_v, 1)

        arrow = label("")
        arrow.setPixmap(icons.pixmap("chevron_right", theme.current().text3, 26, 2.2))
        flow.addWidget(arrow, 0, Qt.AlignmentFlag.AlignVCenter)

        col_t = QVBoxLayout()
        col_t.setSpacing(6)
        col_t.addLayout(_icon_title("music", tr("dk.target")))
        col_t.addWidget(label(tr("dk.target.d"), "faint"))
        self.target = AppChips(controller, d["target_apps"])
        self.target.changed.connect(lambda v: self._set("target_apps", v))
        col_t.addWidget(self.target)
        flow.addLayout(col_t, 1)
        main.lay.addLayout(flow)
        main.lay.addWidget(divider())

        self.reduce = ValueSlider(0.0, 1.0, d["reduce_to"], lambda v: f"{round(v * 100)} %")
        self.reduce.value_committed.connect(lambda v: self._set("reduce_to", round(v, 2)))
        main.lay.addWidget(SettingRow(tr("dk.reduce"), "", None))
        main.lay.addWidget(self.reduce)
        preset = QPushButton(tr("dk.preset"))
        preset.setIcon(icons.icon("sparkles", size=16))
        preset.clicked.connect(self._preset)
        main.lay.addWidget(preset, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(main)

        # --- Medidor en vivo ---
        live = Card()
        live.lay.addLayout(_icon_title("ducking", tr("dk.level")))
        live.lay.addWidget(label(tr("dk.level.d"), "faint", wrap=True))
        # El medidor usa escala de raíz cuadrada; el slider trabaja en esa misma escala
        # para que la línea del medidor y el tirador queden en el mismo sitio.
        self.meter = LevelMeter(14, threshold=d["threshold"], full_scale=0.9)
        mrow = QHBoxLayout()
        mrow.setContentsMargins(8, 0, 76, 0)
        mrow.addWidget(self.meter)
        live.lay.addLayout(mrow)
        live.lay.addWidget(label(tr("dk.sens"), "h3"))
        self.sens = ValueSlider(0.0, 0.9, d["threshold"] ** 0.5, lambda v: f"{round(v * 100)}", steps=180)
        self.sens.value_changed.connect(lambda v: self.meter.set_threshold(v * v))
        self.sens.value_committed.connect(lambda v: self._set("threshold", round(max(0.001, v * v), 4)))
        live.lay.addWidget(self.sens)
        lay.addWidget(live)

        # --- Ajustes finos ---
        adv = Card()
        head = QHBoxLayout()
        head.addWidget(label(tr("dk.advanced"), "h2"))
        head.addStretch(1)
        self.adv_btn = icon_button("chevron_down", "", 18, checkable=True)
        head.addWidget(self.adv_btn)
        adv.lay.addLayout(head)
        self.adv_body = QWidget()
        ab = QVBoxLayout(self.adv_body)
        ab.setContentsMargins(0, 0, 0, 0)
        ab.setSpacing(8)
        for key, lo, hi in (("attack", 0.03, 1.5), ("release", 0.2, 5.0), ("hold", 0.0, 3.0)):
            s = ValueSlider(lo, hi, d[key], lambda v: f"{v:.2f} s")
            s.value_committed.connect(lambda v, k=key: self._set(k, round(v, 2)))
            ab.addWidget(label(tr(f"dk.{key}"), "h3"))
            ab.addWidget(s)
        self.adv_body.setVisible(False)
        self.adv_btn.toggled.connect(self.adv_body.setVisible)
        adv.lay.addWidget(self.adv_body)
        lay.addWidget(adv)
        lay.addStretch(1)

        controller.ducking_state.connect(self._on_state)
        controller.apps_changed.connect(self._refresh_chips)
        self._on_state(0.0, False, 1.0)

    def _set(self, key, value):
        self.c.update("ducking", key, value)
        if key == "enabled":
            self._on_state(0.0, False, 1.0)

    def _preset(self):
        d = self.c.settings.data["ducking"]
        d.update({"voice_apps": ["discord"], "target_apps": ["spotify"], "reduce_to": 0.3,
                  "threshold": 0.05, "attack": 0.15, "release": 1.2, "hold": 0.6, "enabled": True})
        self.c.update("ducking", "enabled", True)
        self.voice.set_apps(d["voice_apps"])
        self.target.set_apps(d["target_apps"])
        self.reduce.set_value(0.3)
        self.sens.set_value(0.05 ** 0.5)
        self.meter.set_threshold(0.05)
        self.enable.setChecked(True)

    def _refresh_chips(self):
        d = self.c.settings["ducking"]
        names = tuple(self.c.app_name(a) for a in d["voice_apps"] + d["target_apps"])
        if names == getattr(self, "_chip_names", None):
            return
        self._chip_names = names
        self.voice.set_apps(d["voice_apps"])
        self.target.set_apps(d["target_apps"])

    def _on_state(self, level, ducking, mult):
        enabled = self.c.settings["ducking"]["enabled"]
        self.meter.set_value(level if enabled else 0.0)
        self.meter.set_active(ducking)
        if not enabled:
            text, obj = tr("dk.state.off"), "pill"
        elif ducking:
            text, obj = f"{tr('dk.state.active')} · {round(mult * 100)} %", "pillWarn"
        else:
            text, obj = tr("dk.state.idle"), "pillAccent"
        self.state.setText(text)
        if self.state.objectName() != obj:
            self.state.setObjectName(obj)
            self.state.style().unpolish(self.state)
            self.state.style().polish(self.state)


def _icon_title(icon_name, text):
    lay = QHBoxLayout()
    lay.setSpacing(8)
    ic = label("")
    ic.setPixmap(icons.pixmap(icon_name, theme.current().accent, 18, 2.0))
    lay.addWidget(ic)
    lay.addWidget(label(text, "h3"))
    lay.addStretch(1)
    return lay
