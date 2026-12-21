"""Sistema de diseño: colores, tipografía y hoja de estilos (QSS)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor, QFont, QFontDatabase


@dataclass
class Palette:
    name: str
    bg: str
    sidebar: str
    surface: str
    surface2: str
    surface3: str
    border: str
    text: str
    text2: str
    text3: str
    accent: str
    accent_text: str
    success: str = "#34D399"
    warning: str = "#FBBF24"
    danger: str = "#F87171"


DARK = dict(name="dark", bg="#0E0E13", sidebar="#13131A", surface="#191921", surface2="#21212B",
            surface3="#2A2A36", border="#2A2A36", text="#EEEEF4", text2="#A3A3B5", text3="#6B6B80")
LIGHT = dict(name="light", bg="#F5F5F9", sidebar="#ECECF2", surface="#FFFFFF", surface2="#F2F2F7",
             surface3="#E6E6EE", border="#E1E1EA", text="#16161E", text2="#575769", text3="#8A8A9C")

ACCENT_PRESETS = ["#A78BFA", "#F472B6", "#60A5FA", "#34D399", "#FBBF24", "#FB7185", "#22D3EE", "#E5E7EB"]

BRAND_A = "#8B5CF6"   # violeta
BRAND_B = "#EC4899"   # rosa

_current: Palette | None = None


def _readable_on(hex_color: str) -> str:
    c = QColor(hex_color)
    lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    return "#14141C" if lum > 0.55 else "#FFFFFF"


def make_palette(theme: str, accent: str) -> Palette:
    base = DARK if theme == "dark" else LIGHT
    return Palette(**base, accent=accent, accent_text=_readable_on(accent))


def set_current(p: Palette) -> None:
    global _current
    _current = p


def current() -> Palette:
    global _current
    if _current is None:
        _current = make_palette("dark", "#A78BFA")
    return _current


def alpha(hex_color: str, a: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{a:.3f})"


def qcolor(hex_color: str, a: float = 1.0) -> QColor:
    c = QColor(hex_color)
    c.setAlphaF(a)
    return c


def ui_font(size: float = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    fams = set(QFontDatabase.families())
    for fam in ("Segoe UI Variable Text", "Segoe UI", "Inter", "DM Sans", "Noto Sans", "DejaVu Sans"):
        if fam in fams:
            break
    else:
        fam = QFont().family()
    f = QFont(fam)
    f.setPointSizeF(size)
    f.setWeight(weight)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def stylesheet(p: Palette) -> str:
    hover = p.surface3
    return f"""
* {{ outline: none; }}
QWidget {{ color: {p.text}; font-size: 10pt; }}
QMainWindow, #root {{ background: {p.bg}; }}
#sidebar {{ background: {p.sidebar}; border-right: 1px solid {p.border}; }}
#content {{ background: {p.bg}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {p.surface3}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p.text3}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

#card {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 14px; }}
#cardSelected {{ background: {alpha(p.accent, 0.08)}; border: 1px solid {alpha(p.accent, 0.65)}; border-radius: 14px; }}
#hero {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 16px; }}
#heroOn {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {alpha(p.accent, 0.22)}, stop:1 {alpha(BRAND_B, 0.10)});
           border: 1px solid {alpha(p.accent, 0.45)}; border-radius: 16px; }}

QLabel#h1 {{ font-size: 19pt; font-weight: 650; }}
QLabel#h2 {{ font-size: 12.5pt; font-weight: 600; }}
QLabel#h3 {{ font-size: 10.5pt; font-weight: 600; }}
QLabel#muted {{ color: {p.text2}; }}
QLabel#faint {{ color: {p.text3}; font-size: 9pt; }}
QLabel#brand {{ font-size: 15pt; font-weight: 700; }}
QLabel#pill {{ background: {p.surface2}; color: {p.text2}; border-radius: 10px; padding: 3px 10px; font-size: 9pt; font-weight: 600; }}
QLabel#pillAccent {{ background: {alpha(p.accent, 0.18)}; color: {p.accent}; border-radius: 10px; padding: 3px 10px; font-size: 9pt; font-weight: 600; }}
QLabel#pillWarn {{ background: {alpha(p.warning, 0.16)}; color: {p.warning}; border-radius: 10px; padding: 3px 10px; font-size: 9pt; font-weight: 600; }}
QLabel#pillDanger {{ background: {alpha(p.danger, 0.16)}; color: {p.danger}; border-radius: 10px; padding: 3px 10px; font-size: 9pt; font-weight: 600; }}
QLabel#pct {{ font-size: 11pt; font-weight: 650; }}

QPushButton {{ background: {p.surface2}; border: 1px solid {p.border}; border-radius: 9px; padding: 7px 14px; font-weight: 600; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:pressed {{ background: {p.surface}; }}
QPushButton:disabled {{ color: {p.text3}; }}
QPushButton#primary {{ background: {p.accent}; color: {p.accent_text}; border: none; }}
QPushButton#primary:hover {{ background: {QColor(p.accent).lighter(110).name()}; }}
QPushButton#ghost {{ background: transparent; border: none; padding: 6px; border-radius: 8px; }}
QPushButton#ghost:hover {{ background: {p.surface2}; }}
QPushButton#ghost:checked {{ background: {alpha(p.accent, 0.18)}; }}

QPushButton#nav {{ background: transparent; border: none; border-radius: 10px; padding: 10px 12px; text-align: left; color: {p.text2}; font-weight: 600; }}
QPushButton#nav:hover {{ background: {p.surface2}; color: {p.text}; }}
QPushButton#nav:checked {{ background: {alpha(p.accent, 0.16)}; color: {p.text}; }}

QPushButton#keychip {{ background: {p.surface2}; border: 1px solid {p.border}; border-bottom: 2px solid {p.surface3};
                       border-radius: 8px; padding: 5px 12px; font-family: "Cascadia Mono", "Consolas", monospace; font-weight: 700; min-width: 64px; }}
QPushButton#keychip:hover {{ border-color: {alpha(p.accent, 0.6)}; }}
QPushButton#keychipEmpty {{ background: transparent; border: 1px dashed {p.surface3}; border-radius: 8px; padding: 5px 12px; color: {p.text3}; min-width: 64px; }}
QPushButton#keychipEmpty:hover {{ border-color: {alpha(p.accent, 0.6)}; color: {p.text2}; }}
QPushButton#keychipActive {{ background: {alpha(p.accent, 0.2)}; border: 1px solid {p.accent}; border-radius: 8px; padding: 5px 12px; color: {p.accent}; font-weight: 700; min-width: 64px; }}

QPushButton#seg {{ background: transparent; border: none; border-radius: 7px; padding: 6px 14px; color: {p.text2}; }}
QPushButton#seg:checked {{ background: {p.surface}; color: {p.text}; border: 1px solid {p.border}; }}
#segbar {{ background: {p.surface2}; border-radius: 9px; }}

QPushButton#swatch {{ border-radius: 13px; min-width: 26px; max-width: 26px; min-height: 26px; max-height: 26px; padding: 0; }}

QSlider {{ min-height: 22px; background: transparent; }}
QSlider::groove:horizontal {{ height: 6px; background: transparent; border: none; margin: 0 8px; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 3px; height: 6px; }}
QSlider::add-page:horizontal {{ background: {p.surface3}; border-radius: 3px; height: 6px; }}
QSlider::handle:horizontal {{ background: {p.text}; width: 10px; height: 10px; margin: -5px -8px; border-radius: 8px; border: 3px solid {p.accent}; }}
QSlider::handle:horizontal:hover {{ background: {p.accent_text}; }}
QSlider::sub-page:horizontal:disabled {{ background: {p.text3}; }}
QSlider::handle:horizontal:disabled {{ border-color: {p.text3}; background: {p.surface3}; }}

QComboBox {{ background: {p.surface2}; border: 1px solid {p.border}; border-radius: 9px; padding: 6px 12px; min-width: 120px; }}
QComboBox:hover {{ border-color: {alpha(p.accent, 0.6)}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: {p.surface}; border: 1px solid {p.border}; selection-background-color: {alpha(p.accent, 0.2)}; selection-color: {p.text}; padding: 4px; outline: none; }}
QLineEdit {{ background: {p.surface2}; border: 1px solid {p.border}; border-radius: 9px; padding: 7px 10px; selection-background-color: {p.accent}; }}
QLineEdit:focus {{ border-color: {p.accent}; }}

QMenu {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 26px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {alpha(p.accent, 0.18)}; }}
QMenu::item:disabled {{ color: {p.text3}; }}
QMenu::separator {{ height: 1px; background: {p.border}; margin: 5px 8px; }}
QMenu::indicator {{ width: 14px; height: 14px; left: 6px; }}
QToolTip {{ background: {p.surface}; color: {p.text}; border: 1px solid {p.border}; border-radius: 6px; padding: 6px 8px; }}
QMessageBox, QInputDialog, QColorDialog, QFileDialog {{ background: {p.surface}; }}
#divider {{ background: {p.border}; max-height: 1px; min-height: 1px; }}
"""
