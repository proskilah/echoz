"""Utilidades de la API de Windows mediante ctypes.

Todo es seguro de importar en otros sistemas (las funciones devuelven valores neutros),
lo que permite ejecutar los tests y previsualizar la interfaz fuera de Windows.
"""

from __future__ import annotations

import ctypes
import functools
import logging
import sys

log = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"

# Marca que ponemos en dwExtraInfo de las teclas que inyectamos nosotros,
# para que nuestro propio hook las ignore.
ECHOZ_INPUT_TAG = 0x45434F5A  # "ECOZ"

if IS_WINDOWS:
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    version = ctypes.WinDLL("version", use_last_error=True)

    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

    INPUT_KEYBOARD = 1
    KEYEVENTF_EXTENDEDKEY = 0x0001
    KEYEVENTF_KEYUP = 0x0002

    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT


def send_key(vk: int) -> bool:
    """Pulsa y suelta una tecla virtual (p. ej. multimedia) con SendInput.

    Las teclas multimedia necesitan KEYEVENTF_EXTENDEDKEY; v7 no lo usaba y por eso
    "siguiente/anterior canción" fallaba a veces.
    """
    if not IS_WINDOWS:
        return False
    down = INPUT(type=INPUT_KEYBOARD)
    down.u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_EXTENDEDKEY, time=0, dwExtraInfo=ECHOZ_INPUT_TAG)
    up = INPUT(type=INPUT_KEYBOARD)
    up.u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, time=0,
                         dwExtraInfo=ECHOZ_INPUT_TAG)
    arr = (INPUT * 2)(down, up)
    sent = user32.SendInput(2, arr, ctypes.sizeof(INPUT))
    return sent == 2


@functools.lru_cache(maxsize=512)
def file_description(exe_path: str) -> str | None:
    """Nombre bonito de un ejecutable ("Spotify", "Discord"...) desde su información de versión."""
    if not IS_WINDOWS or not exe_path:
        return None
    try:
        size = version.GetFileVersionInfoSizeW(exe_path, None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not version.GetFileVersionInfoW(exe_path, 0, size, buf):
            return None
        ptr = ctypes.c_void_p()
        length = wintypes.UINT()
        if not version.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(length)):
            return None
        if length.value < 4:
            return None
        lang, codepage = ctypes.cast(ptr, ctypes.POINTER(wintypes.WORD * 2)).contents
        for key in ("FileDescription", "ProductName"):
            sub = f"\\StringFileInfo\\{lang:04x}{codepage:04x}\\{key}"
            if version.VerQueryValueW(buf, sub, ctypes.byref(ptr), ctypes.byref(length)) and length.value:
                text = ctypes.wstring_at(ptr, length.value - 1).strip()
                if text:
                    return text
    except Exception:
        log.debug("file_description falló para %s", exe_path, exc_info=True)
    return None


def windows_accent_color() -> str | None:
    if not IS_WINDOWS:
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as k:
            val, _ = winreg.QueryValueEx(k, "AccentColor")
        return f"#{val & 0xFF:02x}{(val >> 8) & 0xFF:02x}{(val >> 16) & 0xFF:02x}"
    except Exception:
        return None


def set_app_user_model_id(app_id: str) -> None:
    if IS_WINDOWS:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass
