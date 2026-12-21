import time

import pytest
from PySide6.QtWidgets import QApplication

from echoz.config import Settings
from echoz.core import keys
from echoz.core.audio import FakeAudioBackend
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.hotkeys import HotkeyService
from echoz.core.media import MediaService

VK_INSERT, VK_S, VK_D = 0x2D, 0x53, 0x44


@pytest.fixture()
def ctx(tmp_path):
    app = QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "none.json").load()
    s.pin_app("spotify", "Spotify")["hotkey"] = "S"
    s.pin_app("discord", "Discord")["hotkey"] = "D"
    s.data["hotkeys"]["focus"] = "F8"
    s.data["hotkeys"]["next_app"] = "Ctrl+Right"
    backend = FakeAudioBackend()
    audio = AudioService(lambda: backend)
    hk = HotkeyService()
    c = Controller(s, audio, hk, MediaService())
    osd = []
    c.osd.connect(osd.append)
    c.start()

    def pump(sec=0.3):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    pump(0.4)
    yield c, hk, backend, osd, pump
    c.shutdown()


def press(hk, vk, mods=0):
    blocked = hk.process_key(vk, True, mods)
    hk.process_key(vk, False, 0)
    return blocked


def test_toggle_select_and_volume(ctx):
    c, hk, backend, osd, pump = ctx
    # En pausa: las teclas de volumen y de app pasan a Windows
    assert press(hk, keys.VK_VOLUME_UP) is False
    assert press(hk, VK_S) is False
    assert press(hk, VK_INSERT) is True
    pump()
    assert c.enabled and osd[-1]["kind"] == "state"
    assert press(hk, VK_S) is True
    pump()
    assert c.selected == "spotify"
    assert osd[-1]["kind"] == "volume" and abs(osd[-1]["volume"] - 0.45) < 1e-6
    assert press(hk, keys.VK_VOLUME_UP) is True        # bloqueada: no cambia el volumen general
    pump()
    assert abs(backend.get_volume("spotify")[0] - 0.50) < 1e-6
    assert abs(osd[-1]["volume"] - 0.50) < 1e-6
    press(hk, keys.VK_VOLUME_DOWN); press(hk, keys.VK_VOLUME_DOWN)
    pump()
    assert abs(backend.get_volume("spotify")[0] - 0.40) < 1e-6


def test_hold_volume_key_repeats(ctx):
    c, hk, backend, osd, pump = ctx
    c.set_enabled(True, notify=False); c.select_app("spotify", notify=False)
    for _ in range(3):
        hk.process_key(keys.VK_VOLUME_UP, True, 0)    # autorrepetición de Windows
    hk.process_key(keys.VK_VOLUME_UP, False, 0)
    pump()
    assert abs(backend.get_volume("spotify")[0] - 0.60) < 1e-6


def test_toggle_does_not_repeat(ctx):
    c, hk, backend, osd, pump = ctx
    hk.process_key(VK_INSERT, True, 0)
    hk.process_key(VK_INSERT, True, 0)
    hk.process_key(VK_INSERT, False, 0)
    pump()
    assert c.enabled


def test_focus_mutes_others_and_restores(ctx):
    c, hk, backend, osd, pump = ctx
    backend.set_mute("chrome", True)                    # ya estaba silenciado por el usuario
    pump(2.3)                                           # refresco periódico
    c.set_enabled(True, notify=False); c.select_app("spotify", notify=False)
    press(hk, 0x77)                                     # F8
    pump()
    assert c.focus
    assert backend.get_volume("discord")[1] and not backend.get_volume("spotify")[1]
    press(hk, 0x77)
    pump()
    assert not backend.get_volume("discord")[1]
    assert backend.get_volume("chrome")[1]              # se respeta el silencio previo


def test_pausing_turns_off_focus(ctx):
    c, hk, backend, osd, pump = ctx
    c.set_enabled(True, notify=False); c.select_app("spotify", notify=False)
    c.set_focus(True); pump()
    c.set_enabled(False); pump()
    assert not c.focus and not backend.get_volume("discord")[1]


def test_cycle_and_combo(ctx):
    c, hk, backend, osd, pump = ctx
    c.set_enabled(True, notify=False)
    c.select_app("spotify", notify=False)
    assert press(hk, 0x27, keys.MOD_CTRL) is True       # Ctrl+Right
    pump()
    assert c.selected == "discord"
    assert press(hk, 0x27, 0) is False                  # Right a secas no es el atajo


def test_capture_and_steal(ctx):
    c, hk, backend, osd, pump = ctx
    got = []
    c.capture_done.connect(got.append)
    c.start_capture()
    assert press(hk, VK_D, keys.MOD_SHIFT) is True      # capturada y bloqueada
    pump()
    assert got == ["Shift+D"]
    moved = c.set_hotkey("mute", "S")
    assert moved == "Spotify" and c.settings.app("spotify")["hotkey"] is None
    c.start_capture()
    press(hk, keys.VK_ESCAPE)
    pump()
    assert got[-1] == ""


def test_missing_app_osd(ctx):
    c, hk, backend, osd, pump = ctx
    c.settings.pin_app("obs64", "OBS")
    c.set_enabled(True, notify=False)
    c.select_app("obs64")
    pump()
    assert osd[-1]["volume"] is None


def test_ducking_end_to_end(ctx):
    c, hk, backend, osd, pump = ctx
    c.update("ducking", "enabled", True)                # discord -> spotify (por defecto)
    # FakeAudioBackend: discord "habla" durante 2,5 s de cada 6
    pump(1.5)
    assert backend.get_volume("spotify")[0] < 0.45
    c.update("ducking", "enabled", False)
    pump(0.3)
    assert abs(backend.get_volume("spotify")[0] - 0.45) < 0.02
