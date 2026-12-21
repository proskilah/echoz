"""Pruebas de integración que solo se pueden hacer en Windows (se ejecutan en GitHub Actions).

Comprueban las piezas que tocan la API de Windows de verdad: hook de teclado con
teclas simuladas, iconos de .exe reales, nombres de programas y audio.
"""
import os
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="solo Windows")

NOTEPAD = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "notepad.exe")
EXPLORER = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "explorer.exe")


def pump(sec):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_exe_icon_256():
    from echoz.core import win32
    for exe in (EXPLORER, NOTEPAD):
        raw = win32.exe_icon_rgba(exe, 256)
        assert raw is not None, exe
        w, h, data = raw
        assert w >= 32 and h >= 32 and len(data) == w * h * 4
        assert any(data[3::4]), "el icono no debería estar vacío"


def test_icon_provider_uses_exe_icon(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHOZ_DATA_DIR", str(tmp_path))
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from echoz.ui.app_icons import AppIconProvider
    p = AppIconProvider(auto_download=False)
    p.remember_exe("explorer", EXPLORER, "Explorador")
    assert p.has_real_icon("explorer")
    px = p.pixmap("explorer", 32)
    assert not px.isNull()


def test_file_description():
    from echoz.core import win32
    desc = win32.file_description(NOTEPAD)
    assert desc and "notepad" in desc.lower() or desc and "bloc" in desc.lower()


def test_audio_backend_does_not_crash():
    from echoz.core.audio import WindowsAudioBackend
    b = WindowsAudioBackend()
    apps = b.refresh()          # el runner puede no tener tarjeta de sonido: lista vacía es válido
    assert isinstance(apps, list)
    b.peaks()
    b.close()


def test_microphone_mute_roundtrip():
    from echoz.core.audio import WindowsAudioBackend
    b = WindowsAudioBackend()
    try:
        st = b.get_mic_mute()
        assert st in (True, False, None)          # None: el equipo no tiene micrófono (CI)
        if st is not None:
            assert b.set_mic_mute(not st)
            assert b.get_mic_mute() is (not st)
            b.set_mic_mute(st)
            assert b.get_mic_mute() is st
        else:
            assert b.set_mic_mute(True) is False
    finally:
        b.close()


def test_caret_check_does_not_crash():
    from echoz.core import win32
    assert win32.caret_active() in (True, False)


def test_hotkey_hook_receives_and_blocks_keys():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import ctypes
    from echoz.core import keys
    from echoz.core.hotkeys import HotkeyEntry, WindowsHotkeyService
    from echoz.core.win32 import INPUT, INPUT_KEYBOARD, KEYBDINPUT, KEYEVENTF_KEYUP, user32

    svc = WindowsHotkeyService()
    got, health = [], []
    svc.triggered.connect(lambda a, r: got.append(a))
    svc.health.connect(health.append)
    svc.start()
    pump(0.5)
    if not health or not health[-1]:
        pytest.skip("no se pudo instalar el hook en este entorno")
    F13 = 0x7C
    svc.set_table({keys.Binding(F13): HotkeyEntry("probe", True)})

    def tap(vk):
        arr = (INPUT * 2)(INPUT(type=INPUT_KEYBOARD), INPUT(type=INPUT_KEYBOARD))
        arr[0].u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=0)
        arr[1].u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
        user32.SendInput(2, arr, ctypes.sizeof(INPUT))

    tap(F13)
    pump(0.5)
    assert got == ["probe"]
    # Las teclas que inyecta Echoz (marcadas) se ignoran
    from echoz.core import win32
    arr = (INPUT * 1)(INPUT(type=INPUT_KEYBOARD))
    arr[0].u.ki = KEYBDINPUT(wVk=F13, wScan=0, dwFlags=0, time=0, dwExtraInfo=win32.ECHOZ_INPUT_TAG)
    user32.SendInput(1, arr, ctypes.sizeof(INPUT))
    pump(0.3)
    assert got == ["probe"]
    svc.stop()


def test_send_media_key():
    from echoz.core import win32
    assert win32.send_key(0x7D) is True   # F14: inocuo, solo comprueba SendInput


def test_monitor_name_matches_a_screen():
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from echoz.core import win32
    name = win32.foreground_monitor_name()
    if name is None:
        pytest.skip("sin ventana activa en el runner")
    assert name in [s.name() for s in QGuiApplication.screens()] or os.environ.get("QT_QPA_PLATFORM") == "offscreen"


def test_update_swap_script_really_replaces_exe(tmp_path):
    import shutil
    import subprocess
    from echoz.core.updates import build_swap_script
    src = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "where.exe")
    new = tmp_path / "Echoz.update.exe"
    exe = tmp_path / "Echoz.exe"
    shutil.copy(src, new)
    exe.write_bytes(b"version vieja")
    # Un proceso que vive ~2 s hace de "Echoz" que se está cerrando
    dummy = subprocess.Popen(["ping", "-n", "3", "127.0.0.1"], stdout=subprocess.DEVNULL)
    script = tmp_path / "swap.cmd"
    script.write_text(build_swap_script(dummy.pid, new, exe, "/?"), encoding="mbcs")
    subprocess.Popen(["cmd.exe", "/c", str(script)], creationflags=0x08000000)
    time.sleep(1.0)
    assert exe.read_bytes() == b"version vieja"     # todavía espera al cierre
    dummy.wait()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and new.exists():
        time.sleep(0.3)
    assert not new.exists()
    assert exe.read_bytes() == open(src, "rb").read()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and script.exists():
        time.sleep(0.3)
    assert not script.exists()                       # el script se borra solo
