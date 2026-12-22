"""Atajos globales con un hook de teclado de bajo nivel propio.

Por qué ya no se usa la librería `keyboard`:
  Windows elimina en silencio un hook de teclado si tarda demasiado en responder
  (LowLevelHooksTimeout). Pasa sobre todo justo después de encender el PC, cuando
  todo va lento. `keyboard` nunca lo reinstala, y por eso el script "se quedaba
  muerto" hasta reiniciar Echoz.

Este hook:
  - vive en su propio hilo con su propio bucle de mensajes,
  - hace el mínimo trabajo dentro del callback (consulta una tabla y encola),
  - se reinstala solo cada pocos segundos (watchdog), así que si Windows lo
    elimina se recupera enseguida,
  - lee los modificadores con GetAsyncKeyState, de modo que nunca se quedan
    "pegados",
  - ignora las teclas que inyecta el propio Echoz (multimedia).
"""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

from echoz.core import keys, win32
from echoz.core.typing_detect import TypingDetector

log = logging.getLogger(__name__)

WATCHDOG_MS = 10_000


# Teclas de edición: si estás escribiendo, son para el texto (mover el cursor, borrar…)
EDITING_VKS = frozenset([0x08, 0x09, 0x0D, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2E])


@dataclass(frozen=True)
class HotkeyEntry:
    action: str
    suppress: bool = True
    repeat: bool = False     # permitir autorrepetición al mantener pulsado


class HotkeyService(QObject):
    triggered = Signal(str, bool)   # acción, es_repeticion
    captured = Signal(str)          # binding capturado, "" si se canceló
    health = Signal(bool)           # hook instalado correctamente
    typing_started = Signal()       # se acaba de detectar que el usuario escribe

    def __init__(self, parent=None):
        super().__init__(parent)
        self._table: dict[keys.Binding, HotkeyEntry] = {}
        self._capturing = False
        self._down: set[int] = set()
        self._suppressed: set[int] = set()
        self.last_event = 0.0
        self.typing = TypingDetector()
        self.typing_guard = True                 # ver _belongs_to_text
        self.caret_fn = win32.caret_active       # ¿hay un cursor de texto en la ventana activa?

    # Interfaz común ----------------------------------------------------------
    def set_table(self, table: dict[keys.Binding, HotkeyEntry]) -> None:
        self._table = dict(table)   # reemplazo atómico

    def start_capture(self) -> None:
        self._capturing = True

    def cancel_capture(self) -> None:
        if self._capturing:
            self._capturing = False
            self.captured.emit("")

    @property
    def capturing(self) -> bool:
        return self._capturing

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    # Lógica compartida (también usada por los tests) ---------------------------
    def process_key(self, vk: int, down: bool, mods: int) -> bool:
        """Devuelve True si la tecla debe bloquearse."""
        self.last_event = time.monotonic()
        if vk in keys.MODIFIER_VKS:
            return False
        if self.typing.key(vk, down, mods, self.last_event):
            self.typing_started.emit()
        if not down:
            self._down.discard(vk)
            if vk in self._suppressed:
                self._suppressed.discard(vk)
                return True
            return False

        if self._capturing:
            self._capturing = False
            self._suppressed.add(vk)
            if vk == keys.VK_ESCAPE and mods == 0:
                self.captured.emit("")
            else:
                self.captured.emit(keys.Binding(vk, mods).to_text())
            return True

        entry = self._table.get(keys.Binding(vk, mods))
        if entry is None:
            return False
        if self._belongs_to_text(entry, vk, mods):
            return False
        is_repeat = vk in self._down
        self._down.add(vk)
        if not is_repeat or entry.repeat:
            self.triggered.emit(entry.action, is_repeat)
        if entry.suppress:
            self._suppressed.add(vk)
            return True
        return False


    def _belongs_to_text(self, entry: HotkeyEntry, vk: int, mods: int) -> bool:
        """Flechas, Supr, Inicio… sin modificadores asignadas a un atajo: mientras escribes
        (en un chat, en Discord…) se dejan para el texto en vez de saltar de canción o
        activar el modo focus. Activar/pausar Echoz funciona siempre."""
        if not self.typing_guard or mods or vk not in EDITING_VKS or entry.action == "toggle":
            return False
        if self.typing.is_typing(time.monotonic()):
            return True
        try:
            return bool(self.caret_fn())
        except Exception:
            return False


class WindowsHotkeyService(HotkeyService):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._hook = None
        self._proc = None
        self._installed = False

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="echoz-hotkeys", daemon=True)
        self._thread.start()

    def stop(self):
        if self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT
        if self._thread:
            self._thread.join(1.5)
        self._thread = None

    def _run(self):
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.CallNextHookEx.argtypes = (wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
        user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
        user32.GetAsyncKeyState.restype = ctypes.c_short
        user32.GetMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT)
        user32.SetTimer.argtypes = (wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p)
        user32.SetTimer.restype = ctypes.c_size_t
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE

        WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
        WM_TIMER = 0x0113
        WH_KEYBOARD_LL = 13
        tag = win32.ECHOZ_INPUT_TAG

        def current_mods() -> int:
            m = 0
            if user32.GetAsyncKeyState(0x11) & 0x8000:
                m |= keys.MOD_CTRL
            if user32.GetAsyncKeyState(0x10) & 0x8000:
                m |= keys.MOD_SHIFT
            if user32.GetAsyncKeyState(0x12) & 0x8000:
                m |= keys.MOD_ALT
            if (user32.GetAsyncKeyState(0x5B) | user32.GetAsyncKeyState(0x5C)) & 0x8000:
                m |= keys.MOD_WIN
            return m

        def callback(n_code, w_param, l_param):
            try:
                if n_code == 0:
                    kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    if kb.dwExtraInfo != tag:
                        down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                        mods = current_mods() if down else 0
                        if self.process_key(int(kb.vkCode), down, mods):
                            return 1
            except Exception:
                pass
            return user32.CallNextHookEx(None, n_code, w_param, l_param)

        self._proc = HOOKPROC(callback)
        h_mod = kernel32.GetModuleHandleW(None)

        def install():
            if self._hook:
                user32.UnhookWindowsHookEx(self._hook)
                self._hook = None
            self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, h_mod, 0)
            ok = bool(self._hook)
            if ok != self._installed:
                self._installed = ok
                self.health.emit(ok)
            if not ok:
                log.error("SetWindowsHookExW falló: %s", ctypes.get_last_error())

        self._thread_id = kernel32.GetCurrentThreadId()
        install()
        user32.SetTimer(None, 0, WATCHDOG_MS, None)

        msg = wintypes.MSG()
        while True:
            r = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if r == 0 or r == -1:
                break
            if msg.message == WM_TIMER:
                # Watchdog: reinstalar si no hay teclas pulsadas ni captura en curso
                if not self._down and not self._capturing:
                    install()
                continue
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None


def create_hotkey_service(parent=None) -> HotkeyService:
    if win32.IS_WINDOWS:
        return WindowsHotkeyService(parent)
    return HotkeyService(parent)
