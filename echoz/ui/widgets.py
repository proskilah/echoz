"""Componentes reutilizables de la interfaz."""

from __future__ import annotations

from PySide6.QtCore import (
    Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
    QVBoxLayout, QWidget,
)

from echoz.core import keys
from echoz.i18n import tr
from echoz.ui import icons, theme


def label(text: str, obj: str | None = None, wrap=False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def hbox(*widgets, spacing=10, margins=(0, 0, 0, 0)) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    return lay


def vbox(*widgets, spacing=6, margins=(0, 0, 0, 0)) -> QVBoxLayout:
    lay = QVBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    return lay


class Card(QFrame):
    def __init__(self, parent=None, obj="card", padding=(18, 16, 18, 16), spacing=12):
        super().__init__(parent)
        self.setObjectName(obj)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(*padding)
        self.lay.setSpacing(spacing)


def divider() -> QFrame:
    f = QFrame()
    f.setObjectName("divider")
    return f


def icon_button(name: str, tooltip: str = "", size=18, checkable=False, color=None) -> QPushButton:
    b = QPushButton()
    b.setObjectName("ghost")
    b.setIcon(icons.icon(name, color, size))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tooltip)
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFixedSize(size + 16, size + 16)
    return b


class ToggleSwitch(QAbstractButton):
    """Interruptor animado estilo Windows 11."""

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)
        self.setFixedSize(44, 24)

    def _animate(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def get_knob(self):
        return self._pos

    def set_knob(self, v):
        self._pos = v
        self.update()

    knob = Property(float, get_knob, set_knob)

    def setChecked(self, on):  # noqa: N802 - API de Qt
        super().setChecked(on)
        self._pos = 1.0 if on else 0.0
        self.update()

    def sizeHint(self):
        return QSize(44, 24)

    def paintEvent(self, _):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        on_col = QColor(pal.accent)
        off_col = QColor(pal.surface3)
        t = self._pos
        bg = QColor(
            int(off_col.red() + (on_col.red() - off_col.red()) * t),
            int(off_col.green() + (on_col.green() - off_col.green()) * t),
            int(off_col.blue() + (on_col.blue() - off_col.blue()) * t),
        )
        if not self.isEnabled():
            bg.setAlphaF(0.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 8
        x = r.x() + 4 + (r.width() - d - 8) * t
        p.setBrush(QColor(pal.accent_text if t > 0.5 else pal.text2))
        p.drawEllipse(QRectF(x, r.y() + 4, d, d))


class Segmented(QFrame):
    """Selector de opciones excluyentes (como los de Windows 11)."""

    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], value: str, parent=None):
        super().__init__(parent)
        self.setObjectName("segbar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QPushButton] = {}
        for key, text in options:
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setChecked(key == value)
            self._group.addButton(b)
            self._buttons[key] = b
            lay.addWidget(b)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def set_value(self, key):
        if key in self._buttons:
            self._buttons[key].setChecked(True)


class KeyChip(QPushButton):
    """Muestra una tecla. Al pulsarlo captura una nueva; clic derecho la quita."""

    requested = Signal()     # el usuario quiere capturar
    cleared = Signal()

    def __init__(self, binding: str | None = None, parent=None, empty_text: str | None = None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._binding = binding
        self._capturing = False
        self._empty = empty_text or tr("hk.unset")
        self.clicked.connect(self.requested)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda _: self.cleared.emit())
        self._blink = QTimer(self)
        self._blink.setInterval(500)
        self._blink.timeout.connect(self._tick)
        self._dots = 0
        self._refresh()

    def set_binding(self, binding: str | None):
        self._binding = binding
        self.set_capturing(False)

    def set_capturing(self, on: bool):
        self._capturing = on
        if on:
            self._blink.start()
        else:
            self._blink.stop()
        self._refresh()

    def _tick(self):
        self._dots = (self._dots + 1) % 4
        self.setText(tr("hk.press").rstrip("…").rstrip(".") + "." * self._dots)

    def _refresh(self):
        if self._capturing:
            self.setObjectName("keychipActive")
            self.setText(tr("hk.press"))
        elif self._binding:
            self.setObjectName("keychip")
            self.setText(keys.display(self._binding))
        else:
            self.setObjectName("keychipEmpty")
            self.setText(self._empty)
        self.style().unpolish(self)
        self.style().polish(self)


class LevelMeter(QWidget):
    """Medidor de nivel horizontal con caída suave y marca de umbral opcional."""

    def __init__(self, height=8, parent=None, threshold: float | None = None, full_scale: float = 1.0):
        super().__init__(parent)
        self._value = 0.0
        self._shown = 0.0
        self._threshold = threshold
        self._active = False
        self._full = full_scale
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._decay)

    def _map(self, v: float) -> float:
        # Escala perceptual (raíz) para que la voz baja se vea
        return min(1.0, (max(0.0, v) ** 0.5) / self._full)

    def set_value(self, v: float):
        self._value = v
        if v > self._shown:
            self._shown = v
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def set_threshold(self, t: float | None):
        self._threshold = t
        self.update()

    def set_active(self, on: bool):
        self._active = on
        self.update()

    def _decay(self):
        self._shown = max(self._value, self._shown * 0.86)
        if self._shown < 0.002 and self._value < 0.002:
            self._shown = 0.0
            self._timer.stop()
        self.update()

    def paintEvent(self, _):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0, 0, self.width(), self.height())
        rad = r.height() / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal.surface3))
        p.drawRoundedRect(r, rad, rad)
        w = r.width() * self._map(self._shown)
        if w > 1:
            col = QColor(pal.warning if self._active else pal.accent)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(0, 0, max(w, r.height()), r.height()), rad, rad)
        if self._threshold is not None:
            x = r.width() * self._map(self._threshold)
            p.setPen(QPen(QColor(pal.text), 2))
            p.drawLine(int(x), 0, int(x), int(r.height()))


class AppIcon(QLabel):
    def __init__(self, size=32, parent=None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.setScaledContents(False)

    def set_app(self, app_id: str, name: str = ""):
        from echoz.ui.app_icons import provider
        self.setPixmap(provider().pixmap(app_id, self._size, name))


class ValueSlider(QWidget):
    """Slider con etiqueta de valor a la derecha. Trabaja con floats."""

    value_changed = Signal(float)      # mientras se arrastra
    value_committed = Signal(float)    # al soltar

    def __init__(self, lo: float, hi: float, value: float, fmt, steps=100, parent=None):
        super().__init__(parent)
        self._lo, self._hi, self._steps, self._fmt = lo, hi, steps, fmt
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, steps)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.value_label = QLabel()
        self.value_label.setObjectName("muted")
        self.value_label.setMinimumWidth(58)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.value_label)
        self.set_value(value)
        self.slider.valueChanged.connect(self._changed)
        self.slider.sliderReleased.connect(lambda: self.value_committed.emit(self.value()))
        self._wheel_timer = QTimer(self)
        self._wheel_timer.setSingleShot(True)
        self._wheel_timer.setInterval(400)
        self._wheel_timer.timeout.connect(lambda: self.value_committed.emit(self.value()))

    def value(self) -> float:
        return self._lo + (self._hi - self._lo) * self.slider.value() / self._steps

    def set_value(self, v: float):
        self.slider.blockSignals(True)
        self.slider.setValue(round((v - self._lo) / (self._hi - self._lo) * self._steps))
        self.slider.blockSignals(False)
        self.value_label.setText(self._fmt(self.value()))

    def _changed(self, _):
        v = self.value()
        self.value_label.setText(self._fmt(v))
        self.value_changed.emit(v)
        if not self.slider.isSliderDown():
            self._wheel_timer.start()    # teclado/rueda: guardar al parar


class SettingRow(QWidget):
    """Fila de ajuste: título + descripción a la izquierda, control a la derecha."""

    def __init__(self, title: str, desc: str = "", control: QWidget | None = None, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        t = label(title, "h3")
        texts.addWidget(t)
        if desc:
            d = label(desc, "faint", wrap=True)
            texts.addWidget(d)
        lay.addLayout(texts, 1)
        if control is not None:
            lay.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 6)
        lay.setSpacing(4)
        lay.addWidget(label(title, "h1"))
        lay.addWidget(label(subtitle, "muted", wrap=True))
