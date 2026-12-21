"""Detecta si el usuario está escribiendo (un chat, Discord, el navegador…).

Sirve para no tapar la pantalla con la barra de volumen cuando una tecla de app
(p. ej. «S» para Spotify) se pulsa en mitad de una frase: la app se selecciona
igual, pero sin aviso.

Para no confundir el movimiento de un juego (W A S D, espacio, Q E R…) con
escribir, hacen falta varias teclas DISTINTAS y al menos dos que no sean típicas
de jugar. Si además hay un cursor de texto en la ventana activa, basta con menos.
"""

from __future__ import annotations

from collections import deque

from echoz.core import keys

WINDOW = 1.5          # segundos que se miran hacia atrás

# Teclas que producen texto: 0-9, A-Z, espacio, retroceso y signos
TYPING_VKS = frozenset(
    list(range(0x30, 0x3A)) + list(range(0x41, 0x5B)) + [0x20, 0x08]
    + list(range(0xBA, 0xC1)) + list(range(0xDB, 0xE0)) + [0xE2]
)
# Teclas que se usan mucho jugando: por sí solas no indican que se escribe
GAMING_VKS = frozenset([ord(c) for c in "WASDQERFCXZGVBT123456"] + [0x20])


class TypingDetector:
    def __init__(self):
        self._events: deque[tuple[float, int]] = deque(maxlen=64)
        self._pressed: set[int] = set()

    def key(self, vk: int, down: bool, mods: int, now: float) -> None:
        if not down:
            self._pressed.discard(vk)
            return
        if vk not in TYPING_VKS or mods & (keys.MOD_CTRL | keys.MOD_ALT | keys.MOD_WIN):
            return
        if vk in self._pressed:          # autorrepetición al mantener pulsada
            return
        self._pressed.add(vk)
        self._events.append((now, vk))

    def is_typing(self, now: float, caret: bool = False) -> bool:
        recent = [vk for t, vk in self._events if now - t <= WINDOW]
        if caret and len(recent) >= 2:
            return True
        distinct = set(recent)
        return len(recent) >= 4 and len(distinct) >= 3 and len(distinct - GAMING_VKS) >= 2
