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


def exe_icon_rgba(exe_path: str, size: int = 256) -> tuple[int, int, bytes] | None:
    """Icono de un .exe al tamaño pedido como (ancho, alto, bytes BGRA con alfa directo).

    Usa PrivateExtractIconsW, que devuelve la imagen de 256 px real si el .exe la
    incluye (QFileIconProvider a menudo solo da 32 px).
    """
    if not IS_WINDOWS or not exe_path:
        return None
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)

    class ICONINFO(ctypes.Structure):
        _fields_ = [("fIcon", wintypes.BOOL), ("xHotspot", wintypes.DWORD), ("yHotspot", wintypes.DWORD),
                    ("hbmMask", wintypes.HBITMAP), ("hbmColor", wintypes.HBITMAP)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    class BITMAP(ctypes.Structure):
        _fields_ = [("bmType", wintypes.LONG), ("bmWidth", wintypes.LONG), ("bmHeight", wintypes.LONG),
                    ("bmWidthBytes", wintypes.LONG), ("bmPlanes", wintypes.WORD), ("bmBitsPixel", wintypes.WORD),
                    ("bmBits", ctypes.c_void_p)]

    u32.PrivateExtractIconsW.argtypes = (wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                         ctypes.POINTER(wintypes.HICON), ctypes.POINTER(wintypes.UINT),
                                         wintypes.UINT, wintypes.UINT)
    u32.PrivateExtractIconsW.restype = wintypes.UINT
    u32.GetIconInfo.argtypes = (wintypes.HICON, ctypes.POINTER(ICONINFO))
    u32.DestroyIcon.argtypes = (wintypes.HICON,)
    u32.GetDC.restype = wintypes.HDC
    u32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
    gdi32.GetObjectW.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p)
    gdi32.GetDIBits.argtypes = (wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                                ctypes.c_void_p, wintypes.UINT)
    gdi32.DeleteObject.argtypes = (wintypes.HANDLE,)

    hicon = wintypes.HICON()
    icon_id = wintypes.UINT()
    try:
        n = u32.PrivateExtractIconsW(exe_path, 0, size, size, ctypes.byref(hicon), ctypes.byref(icon_id), 1, 0)
    except Exception:
        return None
    if n == 0 or n == 0xFFFFFFFF or not hicon:
        return None
    info = ICONINFO()
    hdc = None
    try:
        if not u32.GetIconInfo(hicon, ctypes.byref(info)) or not info.hbmColor:
            return None
        bm = BITMAP()
        gdi32.GetObjectW(info.hbmColor, ctypes.sizeof(BITMAP), ctypes.byref(bm))
        w, h = bm.bmWidth, bm.bmHeight
        bih = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=w, biHeight=-h, biPlanes=1,
                               biBitCount=32, biCompression=0)
        buf = ctypes.create_string_buffer(w * h * 4)
        hdc = u32.GetDC(None)
        if not gdi32.GetDIBits(hdc, info.hbmColor, 0, h, buf, ctypes.byref(bih), 0):
            return None
        data = bytearray(buf.raw)
        # Iconos antiguos sin canal alfa: usar la máscara
        if not any(data[3::4]) and info.hbmMask:
            mbuf = ctypes.create_string_buffer(w * h * 4)
            mbih = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=w, biHeight=-h, biPlanes=1,
                                    biBitCount=32, biCompression=0)
            if gdi32.GetDIBits(hdc, info.hbmMask, 0, h, mbuf, ctypes.byref(mbih), 0):
                mask = mbuf.raw
                for i in range(0, len(data), 4):
                    data[i + 3] = 0 if mask[i] else 255
        return w, h, bytes(data)
    except Exception:
        log.debug("exe_icon_rgba falló para %s", exe_path, exc_info=True)
        return None
    finally:
        if hdc:
            u32.ReleaseDC(None, hdc)
        if info.hbmColor:
            gdi32.DeleteObject(info.hbmColor)
        if info.hbmMask:
            gdi32.DeleteObject(info.hbmMask)
        u32.DestroyIcon(hicon)


def foreground_monitor_name() -> str | None:
    """Nombre del monitor de la ventana activa (normalmente el juego).

    Es el mismo texto que devuelve QScreen.name() en Windows (p. ej. DISPLAY2).
    """
    if not IS_WINDOWS:
        return None
    try:
        class MONITORINFOEXW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]

        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
        user32.MonitorFromWindow.restype = wintypes.HMONITOR
        user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.c_void_p)
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        mon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        if not mon:
            return None
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return None
        return mi.szDevice
    except Exception:
        return None


def caret_active() -> bool:
    """True si la ventana activa tiene un cursor de texto (se está escribiendo en algún campo)."""
    if not IS_WINDOWS:
        return False
    try:
        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD), ("hwndActive", wintypes.HWND),
                        ("hwndFocus", wintypes.HWND), ("hwndCapture", wintypes.HWND),
                        ("hwndMenuOwner", wintypes.HWND), ("hwndMoveSize", wintypes.HWND),
                        ("hwndCaret", wintypes.HWND), ("rcCaret", wintypes.RECT)]

        gti = GUITHREADINFO()
        gti.cbSize = ctypes.sizeof(GUITHREADINFO)
        if not user32.GetGUIThreadInfo(0, ctypes.byref(gti)):
            return False
        return bool(gti.hwndCaret) or bool(gti.flags & 0x1)   # GUI_CARETBLINKING
    except Exception:
        return False
