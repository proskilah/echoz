"""Detecta si el usuario está escribiendo (un chat, Discord, el navegador…).

Sirve para no tapar la pantalla con la barra de volumen cuando una tecla de app
(p. ej. «S» para Spotify) se pulsa en mitad de una frase: la app se selecciona
igual, pero sin aviso.

Para no confundir el movimiento de un juego (W A S D, espacio, Q E R…) con
escribir, hacen falta varias teclas DISTINTAS y al menos dos que no sean típicas
de jugar. Si además hay un cursor de texto en la ventana activa, basta con menos.

Una vez detectado, el estado se MANTIENE hasta que dejas de escribir (HOLD segundos
sin teclas de texto, o Escape). Si no, el resultado iría y vendría según las letras de
cada palabra. Las teclas típicas de jugar solo lo alargan hasta GAME_LIMIT segundos
desde la última letra «normal» («desde», «este»…): así, al volver a jugar tras mandar
un mensaje, se termina solo aunque no dejes de moverte.
"""

from __future__ import annotations

from collections import deque

from echoz.core import keys

WINDOW = 1.5          # segundos que se miran hacia atrás
HOLD = 2.5            # sin escribir durante este tiempo = has parado
GAME_LIMIT = 5.0      # máximo que lo mantienen vivo las teclas de juego (W A S D…) por sí solas
RESUME = 10.0         # si hace poco escribías, bastan 2 teclas para volver a detectarlo
VK_ESCAPE = 0x1B

# Teclas que producen texto: 0-9, A-Z, espacio, retroceso y signos
TYPING_VKS = frozenset(
    list(range(0x30, 0x3A)) + list(range(0x41, 0x5B)) + [0x20, 0x08]
    + list(range(0xBA, 0xC1)) + list(range(0xDB, 0xE0)) + [0xE2]
)
# Teclas que se usan mucho jugando: por sí solas no indican que se escribe
GAMING_VKS = frozenset([ord(c) for c in "WASDQERFCXZGVBT123456"] + [0x20])
MOVEMENT_VKS = frozenset([ord(c) for c in "WASD"] + [0x20])
NEAR = 0.6            # segundos antes de la tecla de app en los que otra letra indica una palabra


class TypingDetector:
    def __init__(self):
        self._events: deque[tuple[float, int]] = deque(maxlen=64)
        self._pressed: set[int] = set()
        self._last_text = float("-inf")    # última tecla que no es típica de jugar
        self._until = float("-inf")        # se considera que escribe hasta este momento

    def key(self, vk: int, down: bool, mods: int, now: float) -> bool:
        """Registra una tecla. Devuelve True si con ella se acaba de detectar que escribe."""
        if not down:
            self._pressed.discard(vk)
            return False
        if vk == VK_ESCAPE:                # cierra el chat: fin
            self._events.clear()
            self._until = float("-inf")
            return False
        if vk not in TYPING_VKS or mods & (keys.MOD_CTRL | keys.MOD_ALT | keys.MOD_WIN):
            return False
        if vk in self._pressed:            # autorrepetición al mantener pulsada
            return False
        self._pressed.add(vk)
        self._events.append((now, vk))
        if vk not in GAMING_VKS:
            self._last_text = now
        if now < self._until:
            self._until = max(self._until, min(now + HOLD, self._last_text + GAME_LIMIT))
            return False
        return self.is_typing(now)

    def is_typing(self, now: float, caret: bool = False) -> bool:
        if now < self._until:
            return True
        # list(): el hilo del teclado puede estar añadiendo teclas a la vez
        recent = [vk for t, vk in list(self._events) if now - t <= WINDOW]
        distinct = set(recent)
        text = distinct - GAMING_VKS
        found = (
            (caret and len(recent) >= 2)
            or (now - self._until <= RESUME and len(distinct) >= 2 and len(text) >= 1)
            or (len(recent) >= 4 and len(distinct) >= 3 and len(text) >= 2)
        )
        if found:
            self._until = now + HOLD
        return found

    def looks_like_word(self, since: float, app_keys=frozenset()) -> bool:
        """¿La tecla de app pulsada en «since» parece parte de una palabra?

        Sí, si justo antes o después hay otra letra que no sea de moverse. Antes no
        cuentan las teclas de otras apps: pulsar O y luego S es cambiar de app dos veces.
        """
        for t, vk in list(self._events):
            if vk in MOVEMENT_VKS:
                continue
            if t > since or (since - NEAR <= t and vk not in app_keys):
                return True
        return False
