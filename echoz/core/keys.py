"""Teclas y combinaciones (bindings).

Un binding se guarda como texto legible, p. ej. "Insert", "Ctrl+Shift+S", "VolumeUp".
Internamente es (modificadores, código virtual de Windows).
"""

from __future__ import annotations

from dataclasses import dataclass

# Modificadores (bits)
MOD_CTRL = 1
MOD_SHIFT = 2
MOD_ALT = 4
MOD_WIN = 8

MOD_NAMES = [(MOD_CTRL, "Ctrl"), (MOD_SHIFT, "Shift"), (MOD_ALT, "Alt"), (MOD_WIN, "Win")]

# Códigos virtuales de los modificadores (izq./der./genéricos)
MODIFIER_VKS = {
    0x10: MOD_SHIFT, 0xA0: MOD_SHIFT, 0xA1: MOD_SHIFT,
    0x11: MOD_CTRL, 0xA2: MOD_CTRL, 0xA3: MOD_CTRL,
    0x12: MOD_ALT, 0xA4: MOD_ALT, 0xA5: MOD_ALT,
    0x5B: MOD_WIN, 0x5C: MOD_WIN,
}

VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT = 0xB0
VK_MEDIA_PREV = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_ESCAPE = 0x1B


def _build_tables():
    names = {
        0x08: "Backspace", 0x09: "Tab", 0x0D: "Enter", 0x13: "Pause", 0x14: "CapsLock",
        0x1B: "Esc", 0x20: "Space", 0x21: "PageUp", 0x22: "PageDown", 0x23: "End",
        0x24: "Home", 0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down",
        0x2C: "PrintScreen", 0x2D: "Insert", 0x2E: "Delete", 0x5D: "Menu",
        0x6A: "Num*", 0x6B: "Num+", 0x6D: "Num-", 0x6E: "Num.", 0x6F: "Num/",
        0x90: "NumLock", 0x91: "ScrollLock",
        VK_VOLUME_MUTE: "VolumeMute", VK_VOLUME_DOWN: "VolumeDown", VK_VOLUME_UP: "VolumeUp",
        VK_MEDIA_NEXT: "MediaNext", VK_MEDIA_PREV: "MediaPrev", VK_MEDIA_STOP: "MediaStop",
        VK_MEDIA_PLAY_PAUSE: "MediaPlayPause",
        0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/", 0xC0: "`",
        0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'", 0xE2: "<",
    }
    for i in range(10):
        names[0x30 + i] = str(i)
        names[0x60 + i] = f"Num{i}"
    for i in range(26):
        names[0x41 + i] = chr(0x41 + i)
    for i in range(24):
        names[0x70 + i] = f"F{i + 1}"
    by_name = {v.lower(): k for k, v in names.items()}
    return names, by_name


VK_NAMES, VK_BY_NAME = _build_tables()

# Nombres que usaba la librería `keyboard` en Echoz v7 -> nombre nuevo
LEGACY_ALIASES = {
    "volume up": "VolumeUp", "volume down": "VolumeDown", "volume mute": "VolumeMute",
    "subir volumen": "VolumeUp", "bajar volumen": "VolumeDown",
    "play/pause media": "MediaPlayPause", "play/pause": "MediaPlayPause",
    "next track": "MediaNext", "previous track": "MediaPrev", "prev track": "MediaPrev",
    "stop media": "MediaStop",
    "page up": "PageUp", "page down": "PageDown", "caps lock": "CapsLock",
    "num lock": "NumLock", "scroll lock": "ScrollLock", "print screen": "PrintScreen",
    "esc": "Esc", "escape": "Esc", "return": "Enter", "spacebar": "Space",
    "insert": "Insert", "ins": "Insert", "supr": "Delete", "del": "Delete",
    "inicio": "Home", "fin": "End", "re pag": "PageUp", "av pag": "PageDown",
    "flecha izquierda": "Left", "flecha derecha": "Right", "flecha arriba": "Up", "flecha abajo": "Down",
}

MOD_ALIASES = {
    "ctrl": MOD_CTRL, "control": MOD_CTRL, "left ctrl": MOD_CTRL, "right ctrl": MOD_CTRL,
    "shift": MOD_SHIFT, "left shift": MOD_SHIFT, "right shift": MOD_SHIFT, "mayusculas": MOD_SHIFT,
    "alt": MOD_ALT, "left alt": MOD_ALT, "right alt": MOD_ALT, "alt gr": MOD_ALT,
    "win": MOD_WIN, "windows": MOD_WIN, "left windows": MOD_WIN, "right windows": MOD_WIN,
}

# Etiquetas cortas para mostrar en la UI
DISPLAY = {
    "VolumeUp": "Vol +", "VolumeDown": "Vol −", "VolumeMute": "Mute",
    "MediaNext": "⏭", "MediaPrev": "⏮", "MediaPlayPause": "⏯", "MediaStop": "⏹",
    "PageUp": "RePág", "PageDown": "AvPág", "Delete": "Supr", "Insert": "Insert",
    "Left": "←", "Right": "→", "Up": "↑", "Down": "↓",
}
# En inglés se usan los nombres de las teclas de un teclado en inglés
DISPLAY_EN = {"PageUp": "PgUp", "PageDown": "PgDn", "Delete": "Del"}


@dataclass(frozen=True)
class Binding:
    vk: int
    mods: int = 0

    @staticmethod
    def parse(text: str | None) -> "Binding | None":
        if not text:
            return None
        raw = str(text).strip()
        if not raw:
            return None
        low = raw.lower()
        if low in LEGACY_ALIASES:
            raw = LEGACY_ALIASES[low]
            low = raw.lower()
        if low in VK_BY_NAME:
            return Binding(VK_BY_NAME[low], 0)
        parts = [p.strip() for p in raw.split("+")]
        # "Num+" o "+" como tecla final
        if raw.endswith("+") and len(parts) >= 2:
            parts = parts[:-2] + [parts[-2] + "+"]
        mods = 0
        key = None
        for p in parts:
            pl = p.lower()
            if pl in MOD_ALIASES:
                mods |= MOD_ALIASES[pl]
                continue
            pl = LEGACY_ALIASES.get(pl, p).lower()
            if pl in VK_BY_NAME and key is None:
                key = VK_BY_NAME[pl]
            else:
                return None
        if key is None:
            return None
        return Binding(key, mods)

    def to_text(self) -> str:
        parts = [n for bit, n in MOD_NAMES if self.mods & bit]
        parts.append(VK_NAMES.get(self.vk, f"VK{self.vk:02X}"))
        return "+".join(parts)

    def display(self) -> str:
        parts = [n for bit, n in MOD_NAMES if self.mods & bit]
        name = VK_NAMES.get(self.vk, f"VK{self.vk:02X}")
        from echoz.i18n import language
        table = {**DISPLAY, **DISPLAY_EN} if language() == "en" else DISPLAY
        parts.append(table.get(name, name))
        return " + ".join(parts)

    @property
    def is_media_key(self) -> bool:
        return self.vk in (VK_MEDIA_NEXT, VK_MEDIA_PREV, VK_MEDIA_STOP, VK_MEDIA_PLAY_PAUSE, VK_VOLUME_MUTE)

    @property
    def is_volume_key(self) -> bool:
        return self.mods == 0 and self.vk in (VK_VOLUME_UP, VK_VOLUME_DOWN)


def vk_from_name(name: str) -> int | None:
    b = Binding.parse(name)
    return b.vk if b else None


def normalize(text: str | None) -> str | None:
    """Convierte cualquier formato admitido al formato canónico, o None si no es válido."""
    b = Binding.parse(text)
    return b.to_text() if b else None


def display(text: str | None) -> str:
    b = Binding.parse(text)
    return b.display() if b else ""
