"""8.4: logo nuevo y correcciones pensando en el uso real (escribir, cerrar, nombres)."""
import json
import time

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from echoz.config import Settings
from echoz.core import keys
from echoz.core.audio import FakeAudioBackend, nice_name
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.history import AppHistory
from echoz.core.hotkeys import HotkeyEntry, HotkeyService
from echoz.core.media import MediaService

VK_RIGHT, VK_DELETE, VK_INSERT = 0x27, 0x2E, 0x2D


def test_nice_name():
    assert nice_name("Microsoft® Windows® Operating System", "TextInputHost.exe") == "TextInputHost"
    assert nice_name("Opera GX Internet Browser", "opera.exe") == "Opera GX Internet Browser"
    assert nice_name("Spotify™", "Spotify.exe") == "Spotify"
    assert nice_name(None, "cs2.exe") == "Cs2"
    assert nice_name("x" * 60, "vodka.exe") == "Vodka"


def test_history_drops_windows_components(tmp_path):
    p = tmp_path / "apps.json"
    p.write_text(json.dumps({"textinputhost": {"name": "Microsoft"}, "spotify": {"name": "Spotify"}}), encoding="utf-8")
    assert list(AppHistory(p).load().apps) == ["spotify"]


def test_known_names_for_pinned_apps(tmp_path):
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    s.pin_app("cs2", "cs2")
    c = Controller(s, AudioService(lambda: FakeAudioBackend()), HotkeyService(), MediaService())
    assert c.app_name("cs2") == "Counter-Strike 2"


def _hk(caret=False):
    hk = HotkeyService()
    hk.caret_fn = lambda: caret
    hits = []
    hk.triggered.connect(lambda a, r: hits.append(a))
    hk.set_table({keys.Binding(VK_RIGHT, 0): HotkeyEntry("media_next", False),
                  keys.Binding(VK_DELETE, 0): HotkeyEntry("focus", False),
                  keys.Binding(VK_INSERT, 0): HotkeyEntry("toggle", False),
                  keys.Binding(VK_RIGHT, keys.MOD_CTRL): HotkeyEntry("media_prev", True)})
    return hk, hits


def press(hk, vk, mods=0):
    b = hk.process_key(vk, True, mods)
    hk.process_key(vk, False, 0)
    return b


def test_editing_keys_belong_to_text_field():
    QApplication.instance() or QApplication([])
    hk, hits = _hk(caret=True)                # escribiendo en Discord / un chat
    press(hk, VK_RIGHT); press(hk, VK_DELETE)
    assert hits == []                         # no salta de canción ni activa el focus
    press(hk, VK_INSERT)                      # activar/pausar siempre funciona
    assert press(hk, VK_RIGHT, keys.MOD_CTRL) is True     # con Ctrl sigue siendo atajo
    assert hits == ["toggle", "media_prev"]


def test_editing_keys_after_typing_without_caret():
    QApplication.instance() or QApplication([])
    hk, hits = _hk(caret=False)
    for ch in "HOLA":
        press(hk, ord(ch))
    press(hk, VK_RIGHT)
    assert hits == []                         # acaba de escribir: la flecha es para el texto
    hk.typing = type(hk.typing)()             # sin escribir (jugando): la flecha es el atajo
    press(hk, VK_RIGHT)
    assert hits == ["media_next"]
    hk.typing_guard = False                   # opción desactivada
    hk.caret_fn = lambda: True
    press(hk, VK_DELETE)
    assert hits == ["media_next", "focus"]


def test_typing_guard_follows_setting(tmp_path):
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    hk = HotkeyService()
    c = Controller(s, AudioService(lambda: FakeAudioBackend()), hk, MediaService())
    c.rebuild_hotkeys()
    assert hk.typing_guard is True
    c.update("osd", "hide_while_typing", False)
    assert hk.typing_guard is False


def test_media_service_stops_cleanly():
    m = MediaService()
    m.start()
    m.watch(True, "spotify")
    time.sleep(0.1)
    m.stop()
    assert m._loop is None and m._thread is None
    m.stop()                                  # dos veces no falla


def test_new_logo_renders_all_sizes():
    QApplication.instance() or QApplication([])
    from echoz.ui.icons import logo_pixmap
    for size in (16, 24, 32, 64, 256):
        img = logo_pixmap(size, 1.0).toImage()
        assert img.pixelColor(size // 2, size // 2).alpha() > 0
        mono = logo_pixmap(size, 1.0, mono=QColor("#5B5B6B"), wave_alpha=0.75).toImage()
        corner = mono.pixelColor(size // 2, 1)
        assert corner.alpha() > 0
